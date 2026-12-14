/* Window ordering belongs to this display and compositor session. Stable
 * address/PID identities survive focus changes, minimize and bar restarts. */
#pragma once

static char *task_order_key(TaskWindow *window) {
    return g_strdup_printf("%s:%" G_GINT64_FORMAT,window->address,window->pid);
}
static void task_order_load(Taskbar *bar,int monitor) {
    if(bar->order_monitor==monitor)return;
    bar->order_monitor=monitor;g_hash_table_remove_all(bar->order);
    g_clear_pointer(&bar->order_path,g_free);g_clear_pointer(&bar->order_contents,g_free);
    if(!bar->target_dir)return;
    char *name=g_strdup_printf("xetal-waybar-order-%d.json",monitor);
    bar->order_path=g_build_filename(bar->target_dir,name,NULL);g_free(name);
    GStatBuf file_stat;
    if(g_stat(bar->order_path,&file_stat) || file_stat.st_size>512*1024 ||
       !g_file_get_contents(bar->order_path,&bar->order_contents,NULL,NULL))return;
    JsonParser *parser=json_parser_new();
    if(json_parser_load_from_data(parser,bar->order_contents,-1,NULL)) {
        JsonNode *root=json_parser_get_root(parser);
        if(root && JSON_NODE_HOLDS_ARRAY(root)) {
            JsonArray *rows=json_node_get_array(root);
            for(guint i=0;i<MIN(json_array_get_length(rows),4096);++i) {
                JsonNode *row=json_array_get_element(rows,i);
                if(!JSON_NODE_HOLDS_OBJECT(row))continue;
                JsonObject *entry=json_node_get_object(row);
                const char *address=string_member(entry,"address");gint64 pid=int_member(entry,"pid",-1);
                if(!valid_address(address) || pid<0)continue;
                char *key=g_strdup_printf("%s:%" G_GINT64_FORMAT,address,pid);
                g_hash_table_replace(bar->order,key,GUINT_TO_POINTER(i+1));
            }
        }
    }
    g_object_unref(parser);
}
static guint task_order_rank(Taskbar *bar,GtkWidget *button) {
    TaskWindow *window=g_object_get_data(G_OBJECT(button),"fusion-task-window");
    char *key=task_order_key(window);guint rank=GPOINTER_TO_UINT(g_hash_table_lookup(bar->order,key));g_free(key);
    return rank?rank:G_MAXUINT;
}
static gint task_order_compare(gconstpointer a,gconstpointer b,gpointer data) {
    guint first=task_order_rank(data,GTK_WIDGET(a)),second=task_order_rank(data,GTK_WIDGET(b));
    return (first>second)-(first<second);
}
static void task_order_restore(Taskbar *bar) {
    GList *children=gtk_container_get_children(GTK_CONTAINER(bar->box));
    /* Stable sorting keeps newly opened windows in arrival order at the end. */
    children=g_list_sort_with_data(children,task_order_compare,bar);gint index=0;
    for(GList *it=children;it;it=it->next,++index) {
        gint current;gtk_container_child_get(GTK_CONTAINER(bar->box),it->data,"position",&current,NULL);
        if(current!=index)gtk_box_reorder_child(GTK_BOX(bar->box),it->data,index);
    }
    g_list_free(children);
}
static void task_order_save(Taskbar *bar) {
    JsonBuilder *builder=json_builder_new();json_builder_begin_array(builder);
    GList *children=gtk_container_get_children(GTK_CONTAINER(bar->box));guint rank=0;
    g_hash_table_remove_all(bar->order);
    for(GList *it=children;it;it=it->next) {
        TaskWindow *window=g_object_get_data(G_OBJECT(it->data),"fusion-task-window");
        g_hash_table_insert(bar->order,task_order_key(window),GUINT_TO_POINTER(++rank));
        json_builder_begin_object(builder);
        json_builder_set_member_name(builder,"address");json_builder_add_string_value(builder,window->address);
        json_builder_set_member_name(builder,"pid");json_builder_add_int_value(builder,window->pid);
        json_builder_end_object(builder);
    }
    g_list_free(children);json_builder_end_array(builder);
    JsonNode *root=json_builder_get_root(builder);JsonGenerator *generator=json_generator_new();json_generator_set_root(generator,root);
    char *contents=json_generator_to_data(generator,NULL);
    if(g_strcmp0(contents,bar->order_contents)) {
        if(bar->order_path)g_file_set_contents_full(bar->order_path,contents,-1,G_FILE_SET_CONTENTS_CONSISTENT,0600,NULL);
        g_free(bar->order_contents);bar->order_contents=g_strdup(contents);
    }
    g_free(contents);g_object_unref(generator);json_node_free(root);g_object_unref(builder);
}
static gboolean task_move(TaskWindow *source,TaskWindow *target,gboolean after) {
    if(source==target || source->owner!=target->owner)return FALSE;
    Taskbar *bar=source->owner;gint from,to;
    gtk_container_child_get(GTK_CONTAINER(bar->box),source->button,"position",&from,NULL);
    gtk_container_child_get(GTK_CONTAINER(bar->box),target->button,"position",&to,NULL);
    to+=after;if(from<to)--to;if(from==to)return FALSE;
    gtk_box_reorder_child(GTK_BOX(bar->box),source->button,to);bar->motion.pending=TRUE;
    if(!bar->drag_context)task_order_save(bar);
    /* Allocation will publish the new exact minimize targets. */
    gtk_widget_queue_resize(bar->box);return TRUE;
}
static void task_drop_clear(Taskbar *bar) {
    if(bar->drop_button)gtk_widget_queue_draw(bar->drop_button);
    bar->drop_button=NULL;
}
static void task_drop_at(Taskbar *bar,int x) {
    if(bar->motion.pending)return;
    task_drop_clear(bar);
    GList *children=gtk_container_get_children(GTK_CONTAINER(bar->box));
    for(GList *it=children;it;it=it->next) {
        GtkWidget *button=it->data;int left=0,top=0;
        TaskWindow *window=g_object_get_data(G_OBJECT(button),"fusion-task-window");
        gtk_widget_translate_coordinates(bar->box,bar->root,0,0,&left,&top);
        left+=strip_slot(button)->target.x;
        int width=strip_slot(button)->target.width;
        if(x>=left-1 && x<left+width+1) {
            bar->drop_button=button;bar->drop_after=x>=left+width/2;
            if(bar->drag_button && button!=bar->drag_button) {
                TaskWindow *source=g_object_get_data(G_OBJECT(bar->drag_button),"fusion-task-window");
                task_move(source,window,bar->drop_after);
                bar->drop_button=bar->drag_button;
            }
            gtk_widget_queue_draw(bar->drop_button);break;
        }
    }
    g_list_free(children);
}
static gboolean task_drop_draw(GtkWidget *widget,cairo_t *cr,gpointer data) {
    Taskbar *bar=((TaskWindow *)data)->owner;
    if(bar->drop_button!=widget)return FALSE;
    GdkRGBA color=bar->settings.accent;color.alpha=1;
    double x=bar->drop_after?gtk_widget_get_allocated_width(widget)-2:2;
    cairo_save(cr);gdk_cairo_set_source_rgba(cr,&color);cairo_set_line_width(cr,3);
    cairo_set_line_cap(cr,CAIRO_LINE_CAP_ROUND);cairo_move_to(cr,x,4);
    cairo_line_to(cr,x,gtk_widget_get_allocated_height(widget)-4);cairo_stroke(cr);cairo_restore(cr);
    return FALSE;
}
static TaskWindow *task_drag_source(Taskbar *bar,GdkDragContext *context) {
    GtkWidget *widget=gtk_drag_get_source_widget(context);
    TaskWindow *source=widget?g_object_get_data(G_OBJECT(widget),"fusion-task-window"):NULL;
    /* GTK may use different source/destination contexts for the same drag. */
    return source && source->owner==bar && bar->drag_context?source:NULL;
}
static gboolean task_drag_scroll(gpointer data) {
    Taskbar *bar=data;
    if(!bar->drag_context)return G_SOURCE_CONTINUE;
    GtkAdjustment *adjustment=gtk_scrolled_window_get_hadjustment(GTK_SCROLLED_WINDOW(bar->root));
    int width=gtk_widget_get_allocated_width(bar->root);
    int step=bar->drag_x>=0 && bar->drag_x<24?-16:bar->drag_x<=width && bar->drag_x>width-24?16:0;
    double previous=gtk_adjustment_get_value(adjustment);
    if(step)gtk_adjustment_set_value(adjustment,previous+step);
    if(step)task_drop_at(bar,bar->drag_x);
    return G_SOURCE_CONTINUE;
}
static void task_drag_begin(GtkWidget *widget,GdkDragContext *context,gpointer data) {
    TaskWindow *window=data;Taskbar *bar=window->owner;
    window->dragged=TRUE;bar->drag_context=g_object_ref(context);bar->drag_x=-1;
    offer_workspace_move(window, widget);
    bar->drag_button=widget;bar->drag_committed=FALSE;
    bar->drag_original=g_ptr_array_new_with_free_func(g_object_unref);
    GList *children=gtk_container_get_children(GTK_CONTAINER(bar->box));
    for(GList *it=children;it;it=it->next) {
        g_ptr_array_add(bar->drag_original,g_object_ref(it->data));fusion_preview_destroy(it->data,NULL);
    }
    g_list_free(children);
    xetal_popup_close(&bar->menu);fusion_preview_destroy(widget,NULL);
    strip_drag_tile(widget, context, window->press_x, window->press_y, bar->settings.accent);
    gtk_style_context_add_class(gtk_widget_get_style_context(widget),"dragging");
    bar->drag_scroll_timer=g_timeout_add(70,task_drag_scroll,bar);
}
static void task_drag_end(GtkWidget *widget,GdkDragContext *context,gpointer data) {
    g_object_set_data(G_OBJECT(widget), FUSION_WINDOW_DRAG, NULL);
    Taskbar *bar=((TaskWindow *)data)->owner;task_drop_clear(bar);
    if(bar->alive && !bar->drag_committed && bar->drag_original) {
        for(guint i=0;i<bar->drag_original->len;++i)
            gtk_box_reorder_child(GTK_BOX(bar->box),g_ptr_array_index(bar->drag_original,i),i);
        bar->motion.pending=TRUE;gtk_widget_queue_resize(bar->box);
    }
    gtk_style_context_remove_class(gtk_widget_get_style_context(widget),"dragging");
    g_clear_pointer(&bar->drag_original,g_ptr_array_unref);bar->drag_button=NULL;
    if(bar->drag_scroll_timer)g_source_remove(bar->drag_scroll_timer);
    bar->drag_scroll_timer=0;g_clear_object(&bar->drag_context);
}
static void task_drag_get(GtkWidget *widget,GdkDragContext *context,GtkSelectionData *selection,guint info,guint time,gpointer data) {
    TaskWindow *window=data;
    gtk_selection_data_set(selection,gtk_selection_data_get_target(selection),8,(const guchar *)window->address,strlen(window->address));
}
static gboolean task_drag_motion(GtkWidget *widget,GdkDragContext *context,gint x,gint y,guint time,gpointer data) {
    Taskbar *bar=data;
    if(!task_drag_source(bar,context)){gdk_drag_status(context,0,time);return FALSE;}
    bar->drag_x=x;
    task_drop_at(bar,bar->drag_x);
    gdk_drag_status(context,GDK_ACTION_MOVE,time);return TRUE;
}
static void task_drag_leave(GtkWidget *widget,GdkDragContext *context,guint time,gpointer data) {
    Taskbar *bar=data;task_drop_clear(bar);bar->drag_x=-1;
}
static void task_drag_received(GtkWidget *widget,GdkDragContext *context,gint x,gint y,GtkSelectionData *selection,guint info,guint time,gpointer data) {
    Taskbar *bar=data;TaskWindow *source=task_drag_source(bar,context);
    gboolean valid=source && gtk_selection_data_get_length(selection)==(gint)strlen(source->address) &&
        gtk_selection_data_get_format(selection)==8 &&
        !memcmp(gtk_selection_data_get_data(selection),source->address,strlen(source->address));
    valid=valid && x>=0 && x<=gtk_widget_get_allocated_width(bar->root);
    if(valid) {
        task_drop_at(bar,x);bar->drag_committed=TRUE;task_order_save(bar);
    }
    task_drop_clear(bar);gtk_drag_finish(context,valid,FALSE,time);
}
static gboolean task_drag_key(GtkWidget *widget,GdkEventKey *event,gpointer data) {
    ((TaskWindow *)data)->dragged=FALSE;return FALSE;
}
static gboolean task_drag_failed(GtkWidget *widget,GdkDragContext *context,GtkDragResult result,gpointer data) {
    /* Our strip animates its own rollback. GTK's separate return-to-origin
     * animation would chase a source button that is moving at the same time. */
    return TRUE;
}
static gboolean task_drag_enter(GtkWidget *widget,GdkEventCrossing *event,gpointer data) {
    return ((TaskWindow *)data)->owner->drag_context!=NULL;
}
static void task_drag_attach(TaskWindow *window) {
    static GtkTargetEntry targets[]={{"application/x-fusion-running-window",GTK_TARGET_SAME_APP,0},
                                     {FUSION_WINDOW_DRAG,GTK_TARGET_SAME_APP,1}};
    GtkWidget *button=window->button;
    gtk_drag_source_set(button,GDK_BUTTON1_MASK,targets,G_N_ELEMENTS(targets),GDK_ACTION_MOVE);
    g_signal_connect(button,"drag-begin",G_CALLBACK(task_drag_begin),window);
    g_signal_connect(button,"drag-end",G_CALLBACK(task_drag_end),window);
    g_signal_connect(button,"drag-failed",G_CALLBACK(task_drag_failed),window);
    g_signal_connect(button,"drag-data-get",G_CALLBACK(task_drag_get),window);
    g_signal_connect(button,"key-press-event",G_CALLBACK(task_drag_key),window);
    g_signal_connect(button,"enter-notify-event",G_CALLBACK(task_drag_enter),window);
    g_signal_connect_after(button,"draw",G_CALLBACK(task_drop_draw),window);
}
static void task_drop_attach(Taskbar *bar) {
    /* A stable destination avoids native DnD leave/reenter churn as the
     * individual buttons animate underneath the pointer. */
    static GtkTargetEntry targets[]={{"application/x-fusion-running-window",GTK_TARGET_SAME_APP,0}};
    gtk_drag_dest_set(bar->root,GTK_DEST_DEFAULT_DROP,targets,1,GDK_ACTION_MOVE);
    g_signal_connect(bar->root,"drag-motion",G_CALLBACK(task_drag_motion),bar);
    g_signal_connect(bar->root,"drag-leave",G_CALLBACK(task_drag_leave),bar);
    g_signal_connect(bar->root,"drag-data-received",G_CALLBACK(task_drag_received),bar);
}
