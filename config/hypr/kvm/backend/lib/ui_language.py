"""Use the desktop catalog when the VM editor runs inside Hyper Fusion."""
try:
    from language.fusion_language import tr as tr_ui
except ModuleNotFoundError as error:
    if error.name not in ('language', 'language.fusion_language'):
        raise

    def tr_ui(source):
        return source
