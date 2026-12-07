#pragma once
#include <json-glib/json-glib.h>

static inline const char *fusion_gtk_text(const char *source) {
    static gsize initialized;
    static JsonParser *catalog;
    if (g_once_init_enter(&initialized)) {
        g_autofree gchar *preference = g_build_filename(g_get_user_config_dir(), "hypr", "control_center", "state", "language", NULL);
        g_autofree gchar *code = NULL;
        g_file_get_contents(preference, &code, NULL, NULL);
        if (code) g_strstrip(code);
        if (!code || (!g_str_equal(code, "en_US") && !g_str_equal(code, "pt_BR"))) {
            g_clear_pointer(&code, g_free);
            const gchar *const *languages = g_get_language_names();
            for (guint i = 0; languages[i]; ++i) {
                if (g_str_has_prefix(languages[i], "pt_BR") || g_str_equal(languages[i], "pt")) {
                    code = g_strdup("pt_BR");
                    break;
                }
                if (g_str_has_prefix(languages[i], "en")) break;
            }
        }
        if (g_strcmp0(code, "pt_BR") == 0) {
            g_autofree gchar *file = g_build_filename(g_get_user_config_dir(), "hypr", "language", "pt_BR.json", NULL);
            catalog = json_parser_new();
            if (!json_parser_load_from_file(catalog, file, NULL) ||
                !JSON_NODE_HOLDS_OBJECT(json_parser_get_root(catalog))) g_clear_object(&catalog);
        }
        g_once_init_leave(&initialized, 1);
    }
    if (!catalog) return source;
    JsonObject *strings = json_node_get_object(json_parser_get_root(catalog));
    return json_object_get_string_member_with_default(strings, source, source);
}
