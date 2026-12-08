#pragma once
#include <json-glib/json-glib.h>
#include <string.h>

static inline gchar *fusion_gtk_language(JsonObject *registry) {
    g_autofree gchar *preference = g_build_filename(g_get_user_config_dir(), "hypr", "control_center", "state", "language", NULL);
    gchar *saved = NULL;
    if (g_file_get_contents(preference, &saved, NULL, NULL) && json_object_has_member(registry, g_strstrip(saved)))
        return saved;
    g_free(saved);
    g_autoptr(GList) supported = json_object_get_members(registry);
    const gchar *const *languages = g_get_language_names();
    for (guint i = 0; languages[i]; ++i) {
        g_autofree gchar *locale = g_strndup(languages[i], strcspn(languages[i], ".@"));
        g_strdelimit(locale, "-", '_');
        while (*locale) {
            for (const GList *entry = supported; entry; entry = entry->next) {
                const gchar *code = (const gchar *)entry->data;
                const gsize base_length = strcspn(code, "_");
                if (!g_ascii_strcasecmp(locale, code) || (strlen(locale) == base_length &&
                        !g_ascii_strncasecmp(locale, code, base_length))) return g_strdup(code);
                JsonObject *info = json_object_get_object_member(registry, code);
                if (!json_object_has_member(info, "aliases")) continue;
                JsonArray *aliases = json_object_get_array_member(info, "aliases");
                for (guint j = 0; j < json_array_get_length(aliases); ++j)
                    if (!g_ascii_strcasecmp(locale, json_array_get_string_element(aliases, j))) return g_strdup(code);
            }
            gchar *suffix = strrchr(locale, '_');
            if (!suffix) break;
            *suffix = '\0';
        }
    }
    return g_strdup("en_US");
}

static inline const char *fusion_gtk_text(const char *source) {
    static gsize initialized;
    static JsonParser *catalog;
    if (g_once_init_enter(&initialized)) {
        g_autofree gchar *directory = g_build_filename(g_get_user_config_dir(), "hypr", "language", NULL);
        g_autofree gchar *registry_path = g_build_filename(directory, "languages.json", NULL);
        g_autoptr(JsonParser) registry = json_parser_new();
        g_autofree gchar *code = NULL;
        if (json_parser_load_from_file(registry, registry_path, NULL) && JSON_NODE_HOLDS_OBJECT(json_parser_get_root(registry)))
            code = fusion_gtk_language(json_node_get_object(json_parser_get_root(registry)));
        if (code && !g_str_equal(code, "en_US")) {
            g_autofree gchar *name = g_strconcat(code, ".json", NULL);
            g_autofree gchar *file = g_build_filename(directory, name, NULL);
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
