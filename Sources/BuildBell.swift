import SwiftUI
import UserNotifications

struct BuildBellView: View {
    @Environment(\.openURL) private var openURL
    @ObservedObject var delegate: BuildBell

    var body: some View {
        VStack(spacing: 16) {
            Image(systemName: delegate.symbol)
                .font(.system(size: 48))
                .foregroundStyle(delegate.tint)
                .accessibilityHidden(true)
            Text("BuildBell").font(.title.bold())
            Text(delegate.displayMessage).multilineTextAlignment(.center)
            if delegate.needsNotificationPermission {
                Text("Allow notifications in Settings to receive build and installation results.")
                    .font(.callout)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
                Button("Open Notification Settings") {
                    if let url = URL(string: UIApplication.openNotificationSettingsURLString) {
                        openURL(url)
                    }
                }
                .buttonStyle(.borderedProminent)
            }
            if let detail = delegate.detail {
                Text(detail)
                    .font(.callout)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
                    .textSelection(.enabled)
            }
            if let diagnostic = delegate.diagnostic {
                VStack(alignment: .leading, spacing: 8) {
                    Text("Error details").font(.headline)
                    ScrollView {
                        Text(diagnostic)
                            .font(.system(.footnote, design: .monospaced))
                            .textSelection(.enabled)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .frame(maxHeight: 240)
                }
            }
        }
        .padding(24)
    }
}

final class BellScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene,
              let app = UIApplication.shared.delegate as? BuildBell else { return }
        let window = UIWindow(windowScene: scene)
        window.rootViewController = UIHostingController(rootView: BuildBellView(delegate: app))
        self.window = window
        window.makeKeyAndVisible()
        if let response = options.notificationResponse { app.receive(response) }
    }

    func sceneDidBecomeActive(_ scene: UIScene) {
        guard let app = UIApplication.shared.delegate as? BuildBell else { return }
        app.refreshNotificationPermission()
        app.openPendingURL()
    }
}

@main
final class BuildBell: UIResponder, UIApplicationDelegate, UNUserNotificationCenterDelegate, ObservableObject {
    @Published private var message: String?
    @Published private var notificationAuthorization: UNAuthorizationStatus?
    @Published private(set) var detail: String?
    @Published private(set) var diagnostic: String?
    @Published private(set) var symbol = "bell.badge"
    @Published private(set) var tint: Color = .accentColor

    var displayMessage: String {
        if let message { return message }
        switch notificationAuthorization {
        case .authorized, .provisional, .ephemeral:
            return "Ready to receive notifications."
        default:
            return "Build and install notifications"
        }
    }

    var needsNotificationPermission: Bool {
        notificationAuthorization == .denied || notificationAuthorization == .notDetermined
    }

    private enum FailureStage: String {
        case build, install, verify

        var title: String {
            switch self {
            case .build: "Build failed"
            case .install: "Install failed"
            case .verify: "Installation could not be verified"
            }
        }
    }
    private let center = UNUserNotificationCenter.current()

    func application(_ application: UIApplication, didFinishLaunchingWithOptions options: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        center.delegate = self
        let args = CommandLine.arguments
        if [3, 4].contains(args.count), args[1] == "installed", Self.validID(args[2]) {
            let scheme = args.count == 4 && Self.validScheme(args[3]) ? args[3] : nil
            var info = ["bundle": args[2]]
            info["scheme"] = scheme
            schedule(title: "Installation complete", detail: args[2], info: info)
        } else if args.count == 4, args[1] == "failed", let stage = FailureStage(rawValue: args[2]) {
            var info = ["failure": stage.rawValue]
            if stage == .verify, let diagnostic = ProcessInfo.processInfo.environment["BUILDBELL_DIAGNOSTIC"] {
                info["diagnostic"] = String(diagnostic.prefix(1200))
            }
            schedule(title: stage.title, detail: String(args[3].prefix(120)), info: info)
        } else {
            center.requestAuthorization(options: [.alert, .sound]) { _, _ in
                self.refreshNotificationPermission()
            }
        }
        return true
    }

    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let config = UISceneConfiguration(name: nil, sessionRole: session.role)
        config.delegateClass = BellScene.self
        return config
    }

    private var lastTap: UNNotification?
    private var pendingURL: URL?

    func refreshNotificationPermission() {
        center.getNotificationSettings { settings in
            DispatchQueue.main.async {
                self.notificationAuthorization = settings.authorizationStatus
            }
        }
    }

    func openPendingURL() {
        guard let url = pendingURL, UIApplication.shared.connectedScenes.contains(where: { $0.activationState == .foregroundActive }) else { return }
        pendingURL = nil
        UIApplication.shared.open(url) { opened in
            if !opened { self.status("Could not open the installed app.") }
        }
    }

    static func validID(_ value: String) -> Bool {
        value.range(of: #"^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*$"#, options: .regularExpression) != nil
    }

    static func validScheme(_ scheme: String) -> Bool {
        scheme.range(of: #"^[a-zA-Z][a-zA-Z0-9.+-]*$"#, options: .regularExpression) != nil &&
            !["http", "https", "file", "tel", "sms", "mailto", "shortcuts", "data", "javascript"].contains(scheme.lowercased())
    }

    func status(_ message: String) {
        DispatchQueue.main.async { self.message = message }
    }

    private func schedule(title: String, detail: String, info: [String: String]) {
        let content = UNMutableNotificationContent()
        content.title = title
        content.body = detail
        content.sound = .default
        content.userInfo = info
        center.add(UNNotificationRequest(identifier: UUID().uuidString, content: content, trigger: nil)) { error in
            guard let error else { return }
            if (error as? UNError)?.code == .notificationsNotAllowed {
                self.refreshNotificationPermission()
            } else {
                self.status(error.localizedDescription)
            }
        }
    }

    func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification, withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        completionHandler([.banner, .list, .sound])
    }

    func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse, withCompletionHandler completionHandler: @escaping () -> Void) {
        DispatchQueue.main.async {
            self.receive(response)
            completionHandler()
        }
    }

    func receive(_ response: UNNotificationResponse) {
        let notification = response.notification
        guard response.actionIdentifier == UNNotificationDefaultActionIdentifier else { return }
        if let lastTap, lastTap.request.identifier == notification.request.identifier { return }
        lastTap = notification
        pendingURL = nil
        let content = notification.request.content
        detail = content.body
        diagnostic = nil

        if let rawStage = content.userInfo["failure"] as? String,
           let stage = FailureStage(rawValue: rawStage) {
            diagnostic = content.userInfo["diagnostic"] as? String
            message = stage.title
            symbol = "exclamationmark.triangle.fill"
            tint = .orange
            return
        }

        guard let bundle = content.userInfo["bundle"] as? String, Self.validID(bundle) else { return }
        message = "Installation complete"
        symbol = "checkmark.circle.fill"
        tint = .green
        if bundle != Bundle.main.bundleIdentifier,
           let scheme = content.userInfo["scheme"] as? String, Self.validScheme(scheme) {
            pendingURL = URL(string: scheme + "://")
            openPendingURL()
        }
    }
}
