import SwiftUI
import UserNotifications

struct BuildBellView: View {
    @Environment(\.openURL) private var openURL
    @ObservedObject var delegate: BuildBell

    private static let repositoryURL = URL(string: "https://github.com/TanakaMikihisa/buildbell")!

    var body: some View {
        ViewThatFits(in: .vertical) {
            statusContent
            ScrollView {
                statusContent
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .safeAreaInset(edge: .bottom) {
            VStack(spacing: 0) {
                Text("Made by TanakaMikihisa")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                Link(destination: Self.repositoryURL) {
                    Label("Star BuildBell on GitHub", systemImage: "heart")
                        .font(.footnote.weight(.medium))
                        .multilineTextAlignment(.center)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                }
            }
            .padding(.horizontal, 24)
        }
    }

    private var statusContent: some View {
        VStack(spacing: 16) {
            if let installedApp = delegate.installedApp {
                ZStack {
                    RoundedRectangle(cornerRadius: 16)
                        .fill(.quaternary)
                    if let icon = installedApp.icon {
                        Image(uiImage: icon)
                            .resizable()
                            .scaledToFit()
                    } else {
                        Image(systemName: "app")
                            .font(.system(size: 30))
                            .foregroundStyle(.secondary)
                    }
                }
                .frame(width: 64, height: 64)
                .clipShape(RoundedRectangle(cornerRadius: 16))
                .accessibilityHidden(true)
            }
            Image(systemName: delegate.symbol)
                .font(.system(size: 48))
                .foregroundStyle(delegate.tint)
                .accessibilityHidden(true)
            Text(delegate.installedApp?.name ?? "BuildBell")
                .font(.title.bold())
                .multilineTextAlignment(.center)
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
            if let url = delegate.installedApp?.url {
                Button("Open App") {
                    openURL(url) { accepted in
                        delegate.setAppOpenFailed(!accepted)
                    }
                }
                .buttonStyle(.borderedProminent)
                if delegate.appOpenFailed {
                    Text("Could not open the installed app.")
                        .font(.callout)
                        .foregroundStyle(.secondary)
                        .multilineTextAlignment(.center)
                }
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
        app.openPendingApp()
        app.refreshNotificationPermission()
    }
}

@main
final class BuildBell: UIResponder, UIApplicationDelegate, UNUserNotificationCenterDelegate, ObservableObject {
    struct InstalledApp {
        let name: String
        let icon: UIImage?
        let url: URL?
    }

    private static let appIconBase64Limit = 44_000
    @Published private var message: String?
    @Published private var notificationAuthorization: UNAuthorizationStatus?
    @Published private(set) var detail: String?
    @Published private(set) var diagnostic: String?
    @Published private(set) var installedApp: InstalledApp?
    @Published private(set) var appOpenFailed = false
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
        let environment = ProcessInfo.processInfo.environment
        var info: [String: String] = [:]
        if let name = environment["BUILDBELL_APP_NAME"], !name.isEmpty {
            info["appName"] = String(name.prefix(120))
        }
        if let icon = environment["BUILDBELL_APP_ICON"], icon.utf8.count <= Self.appIconBase64Limit {
            info["icon"] = icon
        }

        if [3, 4].contains(args.count), args[1] == "installed", Self.validID(args[2]) {
            let scheme = args.count == 4 && Self.validScheme(args[3]) ? args[3] : nil
            info["bundle"] = args[2]
            info["scheme"] = scheme
            let name = info["appName"] ?? Self.fallbackAppName(for: args[2])
            schedule(appName: name, state: "Installation complete", info: info)
        } else if args.count == 4, args[1] == "failed", let stage = FailureStage(rawValue: args[2]) {
            let scheme = String(args[3].prefix(120))
            info["failure"] = stage.rawValue
            info["detail"] = scheme
            if stage == .verify, let diagnostic = environment["BUILDBELL_DIAGNOSTIC"] {
                info["diagnostic"] = String(diagnostic.prefix(1200))
            }
            schedule(appName: info["appName"] ?? scheme, state: stage.title, info: info)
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
    private var pendingAppURL: URL?

    func openPendingApp() {
        guard let url = pendingAppURL else { return }
        pendingAppURL = nil
        let tap = lastTap
        UIApplication.shared.open(url) { accepted in
            guard self.lastTap === tap else { return }
            self.appOpenFailed = !accepted
        }
    }

    func refreshNotificationPermission() {
        center.getNotificationSettings { settings in
            DispatchQueue.main.async {
                self.notificationAuthorization = settings.authorizationStatus
            }
        }
    }

    func setAppOpenFailed(_ failed: Bool) {
        DispatchQueue.main.async {
            self.appOpenFailed = failed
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

    private static func fallbackAppName(for bundle: String) -> String {
        bundle.split(separator: ".").last.map(String.init) ?? bundle
    }

    private static func appIcon(_ encoded: String?) -> UIImage? {
        guard let encoded, encoded.utf8.count <= appIconBase64Limit,
              let data = Data(base64Encoded: encoded), let image = UIImage(data: data),
              max(image.size.width, image.size.height) * image.scale <= 1024 else { return nil }
        return image
    }

    private func schedule(appName: String, state: String, info: [String: String]) {
        let content = UNMutableNotificationContent()
        content.title = appName
        content.body = state
        content.sound = .default
        content.userInfo = info
        showResult(content)
        let identifier = UUID().uuidString
        var attachmentFile: URL?
        if let png = Self.appIcon(info["icon"])?.pngData() {
            let file = FileManager.default.temporaryDirectory.appendingPathComponent(identifier + ".png")
            do {
                try png.write(to: file, options: .atomic)
                content.attachments = [try UNNotificationAttachment(identifier: "app-icon", url: file)]
                attachmentFile = file
            } catch {
                try? FileManager.default.removeItem(at: file)
            }
        }
        submitNotification(content, identifier: identifier, attachmentFile: attachmentFile)
    }

    private func submitNotification(_ content: UNMutableNotificationContent, identifier: String, attachmentFile: URL?) {
        center.add(UNNotificationRequest(identifier: identifier, content: content, trigger: nil)) { error in
            if let attachmentFile {
                try? FileManager.default.removeItem(at: attachmentFile)
            }
            guard let error else { return }
            if (error as? UNError)?.code == .notificationsNotAllowed {
                self.refreshNotificationPermission()
            } else if attachmentFile != nil {
                content.attachments = []
                self.submitNotification(content, identifier: identifier, attachmentFile: nil)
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
        showResult(notification.request.content)
        pendingAppURL = installedApp?.url
        if UIApplication.shared.connectedScenes.contains(where: { $0.activationState == .foregroundActive }) {
            openPendingApp()
        }
    }

    private func showResult(_ content: UNNotificationContent) {
        installedApp = nil
        appOpenFailed = false
        detail = nil
        diagnostic = nil

        if let rawStage = content.userInfo["failure"] as? String,
           let stage = FailureStage(rawValue: rawStage) {
            detail = content.userInfo["detail"] as? String ?? content.body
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
        var url: URL?
        if bundle != Bundle.main.bundleIdentifier,
           let scheme = content.userInfo["scheme"] as? String, Self.validScheme(scheme) {
            url = URL(string: scheme + "://")
        }
        let icon = Self.appIcon(content.userInfo["icon"] as? String)
        let name = content.userInfo["appName"] as? String ?? Self.fallbackAppName(for: bundle)
        installedApp = InstalledApp(name: name, icon: icon, url: url)
    }
}
