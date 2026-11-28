import CantoKit
import SwiftUI

/// Plain SwiftUI `State` used through a typealias. In this SDK the bare `@State`
/// spelling resolves to a macro whose plugin only ships with full Xcode, so this
/// keeps the app buildable (and testable as Mac Catalyst) with Command Line Tools.
typealias Local<Value> = SwiftUI.State<Value>

@main
struct CantoCompanionApp: App {
    @Local private var model = AppModel()

    var body: some Scene {
        WindowGroup {
            rootView
                .environment(model)
                .environment(model.settings)
                .environment(model.speaker)
                .tint(.teal)
                #if targetEnvironment(macCatalyst)
                .onAppear(perform: Self.sizeCatalystWindowLikeAnIPhone)
                #endif
        }
    }

    @ViewBuilder private var rootView: some View {
        #if SNAPSHOTS
        if let screen = SnapshotRunner.screen {
            SnapshotRoot(screen: screen).onAppear(perform: SnapshotRunner.captureLater)
        } else {
            RootView()
        }
        #else
        RootView()
        #endif
    }

    #if targetEnvironment(macCatalyst)
    /// The Catalyst build exists to check the iPhone UI on a Mac, so keep the window phone-sized.
    static func sizeCatalystWindowLikeAnIPhone() {
        let size = CGSize(width: 402, height: 874)
        for scene in UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }) {
            scene.sizeRestrictions?.minimumSize = size
            scene.sizeRestrictions?.maximumSize = size
        }
    }
    #endif
}

struct RootView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        if model.library == nil {
            ContentUnavailableView("Content missing", systemImage: "exclamationmark.triangle",
                                   description: Text("Run ios/scripts/export_content.py, then rebuild."))
        } else {
            TabView {
                NavigationStack { TodayView() }
                    .tabItem { Label("Today", systemImage: "sun.max") }
                NavigationStack { LearnView() }
                    .tabItem { Label("Learn", systemImage: "book") }
                NavigationStack { LabsView() }
                    .tabItem { Label("Labs", systemImage: "waveform") }
                NavigationStack { FamilyView() }
                    .tabItem { Label("Family", systemImage: "person.3") }
            }
        }
    }
}
