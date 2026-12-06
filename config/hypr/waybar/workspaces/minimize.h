/* Fireballs inside Waybar's existing task buttons. Their native click handlers,
 * window identity and per-output filtering stay owned by Waybar. */
#pragma once
#include <math.h>

typedef struct {
    gboolean enabled, text, plain;
    int speed;
    GdkRGBA color, accent;
    gint64 checked;
    GtkCssProvider *css;
} BarMinimize;

typedef struct {
    GtkWidget *image, *label;
    guint timer;
    gulong draw, map, unmap, destroy;
    int width, height, speed;
    gboolean plain;
    GdkRGBA color;
    double phase;
} BarFire;

static void bar_minimize_load(BarMinimize *settings) {
    gint64 now = g_get_monotonic_time();
    if (now - settings->checked < 250000) return;
    settings->checked = now;
    const char *override = g_getenv("XETAL_MINIMIZE_CONFIG");
    char *path = override ? g_strdup(override) : g_build_filename(g_get_home_dir(), ".config/hypr/effects/minimize/settings.conf", NULL);
    char *contents = NULL;
    gboolean enabled = TRUE, bar = FALSE, text = TRUE, follow = TRUE;
    settings->plain = FALSE;
    settings->speed = 100;
    gdk_rgba_parse(&settings->color, "#39a9ff");
    settings->accent = settings->color;
    if (g_file_get_contents(path, &contents, NULL, NULL)) {
        char **lines = g_strsplit(contents, "\n", -1);
        for (int i = 0; lines[i]; ++i) {
            if (g_str_has_prefix(lines[i], "presentation=")) bar = !strcmp(lines[i]+13, "waybar");
            else if (g_str_has_prefix(lines[i], "enabled=")) enabled = !strcmp(lines[i]+8, "1");
            else if (g_str_has_prefix(lines[i], "effect=")) settings->plain = !strcmp(lines[i]+7, "none");
            else if (g_str_has_prefix(lines[i], "waybar_text=")) text = !strcmp(lines[i]+12, "1");
            else if (g_str_has_prefix(lines[i], "follow_theme=")) follow = !strcmp(lines[i]+13, "1");
            else if (g_str_has_prefix(lines[i], "color=")) gdk_rgba_parse(&settings->color, lines[i]+6);
            else if (g_str_has_prefix(lines[i], "speed=")) settings->speed = CLAMP(atoi(lines[i]+6), 25, 200);
        }
        g_strfreev(lines); g_free(contents);
    }
    g_free(path);
    settings->enabled = enabled && bar; settings->text = text;
    override = g_getenv("XETAL_MINIMIZE_COLORS");
    path = override ? g_strdup(override) : g_build_filename(g_get_home_dir(), ".config/hypr/theme/current.colors", NULL);
    contents = NULL;
    if (g_file_get_contents(path, &contents, NULL, NULL)) {
        char **lines = g_strsplit(contents, "\n", -1); gboolean window = FALSE;
        for (int i = 0; lines[i]; ++i) {
            if (lines[i][0] == '[') window = !strcmp(lines[i], "[Colors:Window]");
            int r, g, b;
            if (window && sscanf(lines[i], "DecorationFocus=%d,%d,%d", &r, &g, &b) == 3)
                settings->accent = (GdkRGBA){CLAMP(r,0,255)/255., CLAMP(g,0,255)/255., CLAMP(b,0,255)/255., 1};
        }
        g_strfreev(lines); g_free(contents);
    }
    g_free(path);
    if (follow) settings->color = settings->accent;
}

static gboolean bar_fire_draw(GtkWidget *image, cairo_t *cr, gpointer data) {
    BarFire *fire = data;
    if (fire->plain) return FALSE;
    double width = gtk_widget_get_allocated_width(image), height = gtk_widget_get_allocated_height(image);
    double radius = MIN(width, height)*.48, x = width/2, y = height*.57;
    GdkRGBA c = fire->color;
    cairo_pattern_t *glow = cairo_pattern_create_radial(x, y, 1, x, y, radius);
    cairo_pattern_add_color_stop_rgba(glow, 0, 1, .94, .78, .92);
    cairo_pattern_add_color_stop_rgba(glow, .38, c.red, c.green, c.blue, .85);
    cairo_pattern_add_color_stop_rgba(glow, 1, c.red, c.green, c.blue, 0);
    cairo_set_source(cr, glow); cairo_paint(cr); cairo_pattern_destroy(glow);
    /* Small rising tongues leave the app icon readable in front of the glow. */
    for (int i = 0; i < 7; ++i) {
        double offset = (i-3)*radius*.23;
        double flicker = .5+.5*sin(fire->phase*3+i*1.7);
        double base = y+radius*.2, tip = y-radius*(.65+.5*flicker);
        cairo_move_to(cr, x+offset-3, base);
        cairo_curve_to(cr, x+offset-5, y-2, x+offset+3, tip+3, x+offset+sin(fire->phase+i)*3, tip);
        cairo_curve_to(cr, x+offset+6, y-2, x+offset+4, base, x+offset-3, base);
        cairo_set_source_rgba(cr, c.red*.65+.35, c.green*.65+.3, c.blue*.65+.2, .3+.28*flicker);
        cairo_fill(cr);
    }
    return FALSE; /* GtkImage paints its normal icon on top. */
}

static void bar_fire_stop(GtkWidget *widget, gpointer data) {
    BarFire *fire = data;
    if (fire->timer) g_source_remove(fire->timer);
    fire->timer = 0;
}
static gboolean bar_fire_tick(gpointer data) {
    BarFire *fire = data;
    gboolean animated = TRUE;
    g_object_get(gtk_widget_get_settings(fire->image), "gtk-enable-animations", &animated, NULL);
    if (fire->plain || !gtk_widget_get_mapped(fire->image) || !animated) { fire->timer = 0; return G_SOURCE_REMOVE; }
    fire->phase = g_get_monotonic_time()/1000000. * fire->speed/100.;
    gtk_widget_queue_draw(fire->image);
    return G_SOURCE_CONTINUE;
}
static void bar_fire_start(GtkWidget *widget, gpointer data) {
    BarFire *fire = data;
    gboolean animated = TRUE;
    g_object_get(gtk_widget_get_settings(widget), "gtk-enable-animations", &animated, NULL);
    if (!fire->plain && !fire->timer && animated && gtk_widget_get_mapped(widget)) fire->timer = g_timeout_add(33, bar_fire_tick, fire);
}
static void bar_fire_free(gpointer data) {
    BarFire *fire = data;
    bar_fire_stop(NULL, fire);
    if (fire->label) g_object_remove_weak_pointer(G_OBJECT(fire->label), (gpointer *)&fire->label);
    g_free(fire);
}
static void bar_fire_remove(GtkWidget *image) {
    BarFire *fire = g_object_get_data(G_OBJECT(image), "xetal-bar-fire");
    if (!fire) return;
    bar_fire_stop(image, fire);
    g_signal_handler_disconnect(image, fire->draw); g_signal_handler_disconnect(image, fire->map);
    g_signal_handler_disconnect(image, fire->unmap); g_signal_handler_disconnect(image, fire->destroy);
    gtk_widget_set_size_request(image, fire->width, fire->height);
    if (fire->label) gtk_widget_destroy(fire->label);
    g_object_set_data(G_OBJECT(image), "xetal-bar-fire", NULL);
    gtk_widget_queue_draw(image);
}

static GtkWidget *bar_image(GtkWidget *widget) {
    if (GTK_IS_IMAGE(widget)) return widget;
    if (!GTK_IS_CONTAINER(widget)) return NULL;
    GList *children = gtk_container_get_children(GTK_CONTAINER(widget)); GtkWidget *image = NULL;
    for (GList *it = children; it && !image; it = it->next) image = bar_image(it->data);
    g_list_free(children); return image;
}

static void bar_minimize_task(GtkWidget *button, const BarMinimize *settings) {
        if (!GTK_IS_BUTTON(button) || !gtk_style_context_has_class(gtk_widget_get_style_context(button), "taskbar-window")) return;
        GtkWidget *box = gtk_bin_get_child(GTK_BIN(button)), *image = bar_image(box);
        if (!GTK_IS_BOX(box) || !image) return;
        GtkStyleContext *context = gtk_widget_get_style_context(button);
        if (!settings->enabled) {
            bar_fire_remove(image); gtk_style_context_remove_class(context, "fireball-task");
            if (settings->css) gtk_style_context_remove_provider(context, GTK_STYLE_PROVIDER(settings->css));
            return;
        }
        BarFire *fire = g_object_get_data(G_OBJECT(image), "xetal-bar-fire");
        if (!fire) {
            fire = g_new0(BarFire, 1); fire->image = image;
            gtk_widget_get_size_request(image, &fire->width, &fire->height);
            gtk_widget_set_size_request(image, 34, 28);
            fire->draw = g_signal_connect(image, "draw", G_CALLBACK(bar_fire_draw), fire);
            fire->map = g_signal_connect(image, "map", G_CALLBACK(bar_fire_start), fire);
            fire->unmap = g_signal_connect(image, "unmap", G_CALLBACK(bar_fire_stop), fire);
            fire->destroy = g_signal_connect(image, "destroy", G_CALLBACK(bar_fire_stop), fire);
            g_object_set_data_full(G_OBJECT(image), "xetal-bar-fire", fire, bar_fire_free);
            gtk_style_context_add_class(context, "fireball-task");
            if (settings->css) gtk_style_context_add_provider(context, GTK_STYLE_PROVIDER(settings->css), GTK_STYLE_PROVIDER_PRIORITY_APPLICATION+2);
        }
        if (!gdk_rgba_equal(&fire->color, &settings->color) || fire->plain != settings->plain) gtk_widget_queue_draw(image);
        fire->plain = settings->plain;
        if (fire->plain) bar_fire_stop(image, fire);
        fire->color = settings->color; fire->speed = settings->speed;
        if (!fire->label && settings->text) {
            fire->label = gtk_label_new("");
            g_object_add_weak_pointer(G_OBJECT(fire->label), (gpointer *)&fire->label);
            gtk_label_set_ellipsize(GTK_LABEL(fire->label), PANGO_ELLIPSIZE_END);
            gtk_label_set_max_width_chars(GTK_LABEL(fire->label), 18);
            gtk_widget_set_margin_end(fire->label, 6);
            gtk_box_pack_end(GTK_BOX(box), fire->label, FALSE, FALSE, 0);
        }
        if (fire->label) {
            char *title = gtk_widget_get_tooltip_text(box);
            const char *text = title && *title ? title : "Minimized window";
            if (g_strcmp0(gtk_label_get_text(GTK_LABEL(fire->label)), text)) gtk_label_set_text(GTK_LABEL(fire->label), text);
            gtk_widget_set_visible(fire->label, settings->text); g_free(title);
        }
        bar_fire_start(image, fire);
}

static inline void bar_minimize_tasks(GtkWidget *content, const BarMinimize *settings) {
    if (!GTK_IS_CONTAINER(content)) return;
    GList *children = gtk_container_get_children(GTK_CONTAINER(content));
    for (GList *it = children; it; it = it->next) bar_minimize_task(it->data, settings);
    g_list_free(children);
}

static void bar_minimize_init(BarMinimize *settings) {
    settings->css = gtk_css_provider_new();
    gtk_css_provider_load_from_data(settings->css,
        "button.waybar-minimized {background-image:none; background-color:transparent;"
        " border-color:transparent; box-shadow:none; padding:0; margin:0; min-width:0;}"
        "button.fireball-task {padding:0 2px; margin:0 1px; min-width:0; background-image:none;"
        " background-color:transparent; box-shadow:none; border-color:transparent;}"
        "button.fireball-task:hover {background-color:alpha(currentColor,0.12);}"
        "button.fireball-task:focus {border-color:currentColor;}", -1, NULL);
    bar_minimize_load(settings);
}
