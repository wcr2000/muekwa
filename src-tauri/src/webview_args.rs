//! What every web view of the app is started with on Windows. Other systems ignore it.

/// Without `msSpeechRecognitionServiceUseCetoService`, dictation connects to the speech service that WebView2 used up
/// to version 152. The newer one, on from version 153, answers 403 in apps, and the page is told only `network`
/// (<https://github.com/MicrosoftEdge/WebView2Feedback/issues/5724>).
///
/// The rest is what wry passes by default, which this replaces. The app's web views share a data directory, so all of
/// them must have the same arguments: one that differs does not open.
pub const BROWSER_ARGS: &str = "--disable-features=msWebOOUI,msPdfOOUI,msSmartScreenProtection,\
    msSpeechRecognitionServiceUseCetoService --autoplay-policy=no-user-gesture-required";

#[cfg(test)]
mod tests {
    use super::BROWSER_ARGS;

    #[test]
    fn the_features_are_one_list_without_spaces() {
        let args: Vec<&str> = BROWSER_ARGS.split(' ').collect();
        assert_eq!(args, [
            "--disable-features=msWebOOUI,msPdfOOUI,msSmartScreenProtection,msSpeechRecognitionServiceUseCetoService",
            "--autoplay-policy=no-user-gesture-required",
        ]);
    }

    #[test]
    fn every_window_with_a_page_has_them() {
        for (file, source) in [("app.rs", include_str!("app.rs")), ("alarm_window.rs", include_str!("alarm_window.rs"))] {
            let built = source.matches("WebviewWindowBuilder::").count();
            assert!(built > 0, "{file}");
            assert_eq!(source.matches("BROWSER_ARGS").count(), built, "{file}");
        }
    }
}
