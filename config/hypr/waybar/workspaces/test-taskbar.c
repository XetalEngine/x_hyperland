#include "taskbar.c"
static GtkWidget *host;
static GtkContainer *root(wbcffi_module *unused) { return GTK_CONTAINER(host); }
static void settle(void) {
    gint64 end = g_get_monotonic_time()+120000;
    while (g_get_monotonic_time()<end) { while(g_main_context_iteration(NULL,FALSE)); g_usleep(1000); }
}
static JsonObject *client(JsonArray *array, int index) { return json_array_get_object_element(array,index); }
int main(int argc, char **argv) {
    gtk_init(&argc,&argv); g_assert_cmpint(argc,==,2);
    g_unsetenv("HYPRLAND_INSTANCE_SIGNATURE");
    char *path=g_build_filename(argv[1],"minimize.conf",NULL);
    g_file_set_contents(path,"enabled=1\npresentation=waybar\nwaybar_text=1\nfollow_theme=0\ncolor=#ff7020\n",-1,NULL);
    g_setenv("XETAL_MINIMIZE_CONFIG",path,TRUE);
    char *palette=g_build_filename(argv[1],"current.colors",NULL);
    g_file_set_contents(palette,"[Colors:Window]\nDecorationFocus=60,140,220\n",-1,NULL);
    g_setenv("XETAL_MINIMIZE_COLORS",palette,TRUE);
    GtkWidget *top=gtk_window_new(GTK_WINDOW_TOPLEVEL); host=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,0);
    gtk_container_add(GTK_CONTAINER(top),host); wbcffi_init_info info={.get_root_widget=root};
    char *helper=g_build_filename(argv[1],"catalog.py",NULL);
    g_file_set_contents(helper,"print('{}')\n",-1,NULL);
    char *quoted=g_strdup_printf("\"%s\"",helper);wbcffi_config_entry fixture={"helper",quoted};
    Taskbar *bar=wbcffi_init(&info,&fixture,1);
    TaskWindow github={.owner=bar,.app_class="GitHub Desktop",.initial_class="GitHub Desktop",.image=bar->root};
    GIcon *artwork=g_themed_icon_new("github-desktop");
    g_hash_table_replace(bar->icons,g_strdup("github-desktop"),artwork);
    GIcon *resolved=window_icon(&github);
    g_assert_true(g_icon_equal(artwork,resolved));g_object_unref(resolved);
    JsonObject *custom=json_object_new();json_object_set_string_member(custom,"icon","custom-github-art");
    g_hash_table_replace(bar->catalog,g_strdup("github-desktop"),custom);
    g_assert_true(window_app(&github)==custom);
    JsonParser *parser=json_parser_new();
    g_assert_true(json_parser_load_from_data(parser,
        "[{\"address\":\"0x10\",\"pid\":1,\"mapped\":true,\"monitor\":0,\"class\":\"xetal-files\",\"title\":\"Same <title & text>\",\"workspace\":{\"id\":1,\"name\":\"1\"},\"focusHistoryID\":0},"
        "{\"address\":\"0x20\",\"pid\":2,\"mapped\":true,\"monitor\":0,\"class\":\"hypr-control\",\"title\":\"Same <title & text>\",\"workspace\":{\"id\":2,\"name\":\"2\"}},"
        "{\"address\":\"0x30\",\"mapped\":true,\"monitor\":1,\"class\":\"kitty\"},"
        "{\"address\":\"0x40\",\"mapped\":false,\"monitor\":0},"
        "{\"address\":\"0x50\",\"mapped\":true,\"monitor\":0,\"class\":\"xetal-startup-clock\"}]",-1,NULL));
    JsonArray *clients=json_node_get_array(json_parser_get_root(parser));
    bar->active=g_strdup("0x10");
    reconcile(bar,clients,0); bar->ready=TRUE;update_visibility(bar); gtk_widget_show_all(top);settle();
    g_assert_cmpuint(g_hash_table_size(bar->windows),==,2);
    TaskWindow *first=g_hash_table_lookup(bar->windows,"0x10"), *second=g_hash_table_lookup(bar->windows,"0x20");
    g_assert_true(gtk_widget_get_visible(first->button));g_assert_true(gtk_widget_get_visible(second->label));
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(first->label)),==,"Same <title & text>");
    /* A popup retains its window identity even if a snapshot removes the button. */
    JsonObject *entry=json_object_new();json_object_set_string_member(entry,"id","fixture.desktop");
    json_object_set_boolean_member(entry,"pinned",FALSE);
    g_hash_table_insert(bar->catalog,g_strdup("xetal-files"),entry);
    GtkWidget *menu=app_menu(first);GList *choices=gtk_container_get_children(GTK_CONTAINER(menu));
    g_assert_cmpint(g_list_length(choices),==,4);
    g_assert_cmpstr(gtk_menu_item_get_label(choices->data),==,"Pin to Waybar");
    g_assert_cmpstr(gtk_menu_item_get_label(choices->next->data),==,"Change icon…");
    g_assert_cmpstr(gtk_menu_item_get_label(g_list_last(choices)->data),==,"Close");g_list_free(choices);
    g_signal_emit_by_name(menu,"selection-done");settle();g_assert_null(bar->menu);
    json_object_set_boolean_member(entry,"pinned",TRUE);menu=app_menu(first);
    choices=gtk_container_get_children(GTK_CONTAINER(menu));
    g_assert_cmpstr(gtk_menu_item_get_label(choices->data),==,"Unpin from Waybar");g_list_free(choices);
    gtk_widget_destroy(menu);settle();g_assert_null(bar->menu);
    menu=app_menu(first);xetal_popup_close(&bar->menu);g_assert_null(bar->menu);
    g_assert_null(g_object_get_data(G_OBJECT(first->image),"xetal-bar-fire"));
    g_assert_true(gtk_style_context_has_class(gtk_widget_get_style_context(first->button),"active"));
    /* Actual focus, rather than last-focus history, owns the highlight. */
    g_free(bar->active);bar->active=g_strdup("0x20");reconcile(bar,clients,0);
    g_assert_false(gtk_style_context_has_class(gtk_widget_get_style_context(first->button),"active"));
    g_assert_true(gtk_style_context_has_class(gtk_widget_get_style_context(second->button),"active"));
    g_clear_pointer(&bar->active,g_free);reconcile(bar,clients,0);
    g_assert_false(gtk_style_context_has_class(gtk_widget_get_style_context(second->button),"active"));
    bar->active=g_strdup("0x10");reconcile(bar,clients,0);
    /* A custom orange flame must not change the theme-blue focus background. */
    g_object_set(gtk_widget_get_settings(top),"gtk-enable-animations",FALSE,NULL);settle();
    GdkRGBA *background=NULL;
    gtk_style_context_get(gtk_widget_get_style_context(first->button),GTK_STATE_FLAG_NORMAL,"background-color",&background,NULL);
    g_assert_cmpfloat_with_epsilon(background->blue,220./255.,.01);
    g_assert_cmpfloat_with_epsilon(background->alpha,.18,.01);gdk_rgba_free(background);
    g_assert_cmpfloat_with_epsilon(bar->settings.color.red,1.,.01);
    g_file_set_contents(palette,"[Colors:Window]\nDecorationFocus=210,110,160\n",-1,NULL);
    bar->settings.checked=0;refresh(bar);settle();
    gtk_style_context_get(gtk_widget_get_style_context(first->button),GTK_STATE_FLAG_NORMAL,"background-color",&background,NULL);
    g_assert_cmpfloat_with_epsilon(background->red,210./255.,.01);gdk_rgba_free(background);
    g_object_set(gtk_widget_get_settings(top),"gtk-enable-animations",TRUE,NULL);
    GtkAllocation original;gtk_widget_get_allocation(second->button,&original);
    JsonObject *workspace=json_object_get_object_member(client(clients,0),"workspace");
    json_object_set_string_member(workspace,"name","special:xetal-minimized-ws-1");
    json_object_remove_member(workspace,"id"); /* Hyprland 0.57 special workspace */
    reconcile(bar,clients,0);settle();
    g_assert_true(g_hash_table_lookup(bar->windows,"0x10")==first);
    g_assert_nonnull(g_object_get_data(G_OBJECT(first->image),"xetal-bar-fire"));
    g_assert_false(gtk_style_context_has_class(gtk_widget_get_style_context(first->button),"active"));
    GtkAllocation minimized;gtk_widget_get_allocation(second->button,&minimized);
    g_assert_cmpint(original.x,==,minimized.x);
    /* No effect stops animation without removing titles or moving neighbours. */
    g_file_set_contents(path,"enabled=1\npresentation=waybar\neffect=none\nwaybar_text=1\n",-1,NULL);
    bar->settings.checked=0;bar_minimize_load(&bar->settings);reconcile(bar,clients,0);settle();
    BarFire *plain=g_object_get_data(G_OBJECT(first->image),"xetal-bar-fire");
    g_assert_nonnull(plain);g_assert_true(plain->plain);g_assert_cmpuint(plain->timer,==,0);
    g_assert_true(gtk_widget_get_visible(first->label));
    gtk_widget_get_allocation(second->button,&minimized);g_assert_cmpint(original.x,==,minimized.x);
    g_file_set_contents(path,"enabled=1\npresentation=waybar\neffect=fireball\nwaybar_text=1\n",-1,NULL);
    bar->settings.checked=0;bar_minimize_load(&bar->settings);reconcile(bar,clients,0);settle();
    g_assert_false(plain->plain);g_assert_cmpuint(plain->timer,>,0);
    json_object_set_string_member(workspace,"name","1");json_object_set_int_member(workspace,"id",1);
    json_object_set_boolean_member(client(clients,0),"hidden",TRUE); /* Restoring animation temporarily hides the live surface. */
    reconcile(bar,clients,0);settle();
    g_assert_true(g_hash_table_lookup(bar->windows,"0x10")==first);
    g_assert_null(g_object_get_data(G_OBJECT(first->image),"xetal-bar-fire"));
    GtkAllocation restored;gtk_widget_get_allocation(second->button,&restored);g_assert_cmpint(restored.x,==,original.x);
    json_object_set_boolean_member(client(clients,0),"hidden",FALSE);reconcile(bar,clients,0);
    json_object_set_string_member(client(clients,0),"title","Changed title");reconcile(bar,clients,0);
    g_assert_cmpstr(gtk_label_get_text(GTK_LABEL(first->label)),==,"Changed title");
    g_assert_true(g_hash_table_lookup(bar->windows,"0x10")==first);
    bar->settings.text=FALSE;present(first);g_assert_false(gtk_widget_get_visible(first->label));
    menu=app_menu(first);
    json_object_set_boolean_member(client(clients,0),"mapped",FALSE);reconcile(bar,clients,0);
    g_assert_cmpuint(g_hash_table_size(bar->windows),==,1);g_assert_true(g_hash_table_lookup(bar->windows,"0x20")==second);
    choices=gtk_container_get_children(GTK_CONTAINER(menu));
    g_assert_cmpstr(g_object_get_data(G_OBJECT(choices->data),"app-id"),==,"fixture.desktop");
    GVariant *close_target=g_object_get_data(G_OBJECT(g_list_last(choices)->data),FUSION_WINDOW_CLOSE_TARGET);
    const char **close_argv=g_variant_get_strv(close_target,NULL);
    g_assert_cmpstr(close_argv[2],==,"0x10");g_assert_cmpstr(close_argv[4],==,"1");g_free(close_argv);
    g_list_free(choices);xetal_popup_close(&bar->menu);
    /* Invalid/failed refreshes preserve surviving windows. */
    ++bar->refs;GTask *failed=g_task_new(NULL,NULL,NULL,NULL);
    g_task_return_new_error(failed,G_IO_ERROR,G_IO_ERROR_TIMED_OUT,"fixture timeout");
    completed(NULL,G_ASYNC_RESULT(failed),bar);g_object_unref(failed);
    g_assert_true(g_hash_table_lookup(bar->windows,"0x20")==second);
    reconcile(bar,clients,1);g_assert_cmpuint(g_hash_table_size(bar->windows),==,1);g_assert_nonnull(g_hash_table_lookup(bar->windows,"0x30"));
    JsonParser *monitors=json_parser_new();json_parser_load_from_data(monitors,"[{\"id\":4,\"x\":-1080,\"y\":240},{\"id\":0,\"x\":0,\"y\":0}]",-1,NULL);
    g_assert_cmpint(monitor_id(json_node_get_array(json_parser_get_root(monitors)),-1080,240),==,4);g_object_unref(monitors);
    /* Teardown while a real asynchronous socket request is outstanding. */
    bar->socket=g_build_filename(argv[1],"missing.sock",NULL);refresh(bar);wbcffi_deinit(bar);settle();
    for(int i=0;i<20;++i){bar=wbcffi_init(&info,&fixture,1);reconcile(bar,clients,0);wbcffi_deinit(bar);}
    gtk_widget_destroy(top);settle();g_object_unref(parser);g_free(path);g_free(palette);
    g_free(helper);g_free(quoted);
    g_print("PASS: open/minimized/restored buttons persist; duplicate titles, active state, fixed positions, monitor filtering, close, failed reads and pending teardown.\n");
    return 0;
}
