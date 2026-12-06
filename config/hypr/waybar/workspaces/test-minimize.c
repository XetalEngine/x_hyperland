/* Real GTK lifecycle and pixels, using the same structure as Waybar's taskbar. */
#include "button.c"
static GtkWidget *host, *bar, *group, *regular, *app, *image, *label;
static int restored;
static GtkContainer *get_root(wbcffi_module *unused) { return GTK_CONTAINER(host); }
static void restore(GtkButton *unused, gpointer data) { ++restored; }
static void settle(void) {
    gint64 end = g_get_monotonic_time()+150000;
    while (g_get_monotonic_time()<end) { while(g_main_context_iteration(NULL,FALSE)); g_usleep(1000); }
}
static GtkWidget *workspace(const char *text, gboolean special) {
    GtkWidget *button=gtk_button_new(), *box=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,0), *title=gtk_label_new(text);
    gtk_style_context_add_class(gtk_widget_get_style_context(title), "workspace-label");
    if(special)gtk_style_context_add_class(gtk_widget_get_style_context(button), "special");
    gtk_container_add(GTK_CONTAINER(button),box);gtk_box_pack_start(GTK_BOX(box),title,FALSE,FALSE,0);
    gtk_box_pack_start(GTK_BOX(bar),button,FALSE,FALSE,0);return button;
}
static void create_app(void) {
    app=gtk_button_new();GtkWidget *box=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,0);
    gtk_style_context_add_class(gtk_widget_get_style_context(app),"taskbar-window");
    gtk_widget_set_tooltip_text(box,"Files <Archive & Downloads>");
    image=gtk_image_new_from_icon_name("system-file-manager",GTK_ICON_SIZE_MENU);
    gtk_box_pack_start(GTK_BOX(box),image,FALSE,FALSE,0);gtk_container_add(GTK_CONTAINER(app),box);
    gtk_box_pack_start(GTK_BOX(gtk_bin_get_child(GTK_BIN(group))),app,FALSE,FALSE,0);
    g_signal_connect(app,"clicked",G_CALLBACK(restore),NULL);
}
int main(int argc,char **argv) {
    gtk_init(&argc,&argv);g_assert_cmpint(argc,==,2);
    char *config=g_build_filename(argv[1],"minimize.conf",NULL);g_setenv("XETAL_MINIMIZE_CONFIG",config,TRUE);
    g_file_set_contents(config,"enabled=1\npresentation=dock\n",-1,NULL);
    GtkWidget *window=gtk_window_new(GTK_WINDOW_TOPLEVEL), *row=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,0);
    gtk_container_add(GTK_CONTAINER(window),row);bar=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,0);gtk_widget_set_name(bar,"workspaces");
    gtk_box_pack_start(GTK_BOX(row),bar,FALSE,FALSE,0);regular=workspace("1 ",FALSE);group=workspace("xetal-minimized-ws-1 ",TRUE);
    create_app();host=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,0);gtk_box_pack_start(GTK_BOX(row),host,FALSE,FALSE,0);
    wbcffi_init_info info={.get_root_widget=get_root};Workspaces *owner=wbcffi_init(&info,NULL,0);
    gtk_widget_show_all(window);settle();label=find_widget(group,"workspace-label",TRUE);
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(label)),==,"M1 ");
    GtkWidget *apps=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,0), *ordinary=gtk_button_new_with_label("Open app");
    gtk_widget_set_name(apps,"running-apps");gtk_box_pack_start(GTK_BOX(row),apps,FALSE,FALSE,0);
    gtk_style_context_add_class(gtk_widget_get_style_context(ordinary),"taskbar-window");
    Decoration *normal=g_object_get_data(G_OBJECT(regular),"xetal-workspace-decoration");
    gtk_box_pack_start(GTK_BOX(normal->content),ordinary,FALSE,FALSE,0);gtk_widget_show(ordinary);
    g_file_set_contents(config,"enabled=1\npresentation=waybar\nwaybar_text=1\nfollow_theme=0\ncolor=#ff7020\n",-1,NULL);
    owner->minimize.checked=0;refresh(owner);settle();
    g_assert_false(gtk_widget_get_visible(label));g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(label)),==,"");
    gtk_label_set_text(GTK_LABEL(label),"xetal-minimized-ws-1 ");g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(label)),==,"");
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(find_widget(regular,"workspace-label",TRUE))),==,"1 ");
    BarFire *fire=g_object_get_data(G_OBJECT(image),"xetal-bar-fire");g_assert_nonnull(fire);g_assert_cmpuint(fire->timer,>,0);
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(fire->label)),==,"Files <Archive & Downloads>");
    gtk_button_clicked(GTK_BUTTON(app));g_assert_cmpint(restored,==,1);
    GdkPixbuf *shot=gdk_pixbuf_get_from_window(gtk_widget_get_window(window),0,0,gtk_widget_get_allocated_width(window),gtk_widget_get_allocated_height(window));
    char *png=g_build_filename(argv[1],"waybar-fireball.png",NULL);g_assert_true(gdk_pixbuf_save(shot,png,"png",NULL,NULL));g_object_unref(shot);g_free(png);
    g_object_set_data(G_OBJECT(apps),"xetal-tasks-ready",GINT_TO_POINTER(1));refresh(owner);settle();
    g_assert_false(gtk_widget_get_visible(group));g_assert_false(gtk_widget_get_visible(ordinary));
    g_assert_null(g_object_get_data(G_OBJECT(image),"xetal-bar-fire"));
    g_object_set_data(G_OBJECT(apps),"xetal-tasks-ready",NULL);refresh(owner);settle();
    g_assert_true(gtk_widget_get_visible(group));g_assert_true(gtk_widget_get_visible(ordinary));
    fire=g_object_get_data(G_OBJECT(image),"xetal-bar-fire");g_assert_nonnull(fire);
    g_file_set_contents(config,"enabled=1\npresentation=waybar\neffect=none\nwaybar_text=1\n",-1,NULL);
    owner->minimize.checked=0;refresh(owner);settle();
    g_assert_true(fire->plain);g_assert_cmpuint(fire->timer,==,0);
    g_assert_true(gtk_widget_get_visible(fire->label));
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(fire->label)),==,"Files <Archive & Downloads>");
    g_file_set_contents(config,"enabled=1\npresentation=waybar\neffect=fireball\nwaybar_text=1\n",-1,NULL);
    owner->minimize.checked=0;refresh(owner);settle();g_assert_false(fire->plain);
    g_object_set(gtk_widget_get_settings(image),"gtk-enable-animations",FALSE,NULL);settle();g_assert_cmpuint(fire->timer,==,0);
    gtk_widget_hide(window);settle();g_assert_cmpuint(fire->timer,==,0);
    g_object_set(gtk_widget_get_settings(image),"gtk-enable-animations",TRUE,NULL);gtk_widget_show(window);settle();g_assert_cmpuint(fire->timer,>,0);
    g_file_set_contents(config,"enabled=1\npresentation=waybar\nwaybar_text=0\n",-1,NULL);owner->minimize.checked=0;refresh(owner);
    g_assert_false(gtk_widget_get_visible(fire->label));
    /* Waybar replaces all task widgets on window events; callbacks die with them. */
    for(int i=0;i<25;++i){
        wbcffi_deinit(owner);gtk_widget_destroy(app);create_app();
        owner=wbcffi_init(&info,NULL,0);gtk_widget_show_all(window);settle();
        g_assert_nonnull(g_object_get_data(G_OBJECT(image),"xetal-bar-fire"));
    }
    g_file_set_contents(config,"enabled=1\npresentation=stack\n",-1,NULL);owner->minimize.checked=0;refresh(owner);settle();
    g_assert_null(g_object_get_data(G_OBJECT(image),"xetal-bar-fire"));g_assert_true(gtk_widget_get_visible(label));
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(label)),==,"M1 ");
    int width,height;gtk_widget_get_size_request(image,&width,&height);g_assert_cmpint(width,==,-1);g_assert_cmpint(height,==,-1);
    gtk_button_clicked(GTK_BUTTON(app));g_assert_cmpint(restored,==,2);
    wbcffi_deinit(owner);gtk_widget_destroy(window);settle();g_free(config);
    g_print("PASS: Waybar fireballs, title text, native restore, M label suppression, reduced motion, hide/show, repeated widget replacement and mode restoration.\n");return 0;
}
