/* Menus can lose their Wayland popup grab without selection-done (for
 * example when the pointer crosses outputs). Always release the owner slot.
 * Defer destruction until activation/default GTK handlers have finished. */
#pragma once
#include <gtk/gtk.h>

typedef struct {
    GtkWidget *menu, **slot;
    guint dispose;
    void (*closed)(gpointer);
    gpointer owner;
} XetalPopup;

static gboolean xetal_popup_dispose(gpointer data) {
    XetalPopup *popup = data;
    popup->dispose = 0;
    if (gtk_widget_get_mapped(popup->menu)) gtk_menu_popdown(GTK_MENU(popup->menu));
    gtk_widget_destroy(popup->menu);
    return G_SOURCE_REMOVE;
}
static void xetal_popup_finished(GtkWidget *menu, gpointer data) {
    XetalPopup *popup = data;
    if (!popup->dispose) popup->dispose = g_idle_add(xetal_popup_dispose, popup);
}
static void xetal_popup_destroyed(GtkWidget *menu, gpointer data) {
    XetalPopup *popup = data;
    if (popup->dispose) g_source_remove(popup->dispose);
    if (*popup->slot == menu) *popup->slot = NULL;
    if (popup->closed) popup->closed(popup->owner);
    g_free(popup);
}
static gboolean xetal_popup_grab_broken(GtkWidget *menu, GdkEventGrabBroken *event, gpointer data) {
    /* Submenus legitimately take over the grab. A lost external grab does not. */
    if (!event->implicit && !event->grab_window) xetal_popup_finished(menu, data);
    return FALSE;
}
static inline void xetal_popup_close(GtkWidget **slot) {
    if (!*slot) return;
    GtkWidget *menu = *slot;
    if (gtk_widget_get_mapped(menu)) gtk_menu_popdown(GTK_MENU(menu));
    gtk_widget_destroy(menu);
}
static inline void xetal_popup_track(GtkWidget *menu, GtkWidget **slot,
                                     void (*closed)(gpointer), gpointer owner) {
    xetal_popup_close(slot);
    *slot = menu;
    XetalPopup *popup = g_new0(XetalPopup, 1);
    *popup = (XetalPopup){.menu=menu, .slot=slot, .closed=closed, .owner=owner};
    g_signal_connect(menu, "selection-done", G_CALLBACK(xetal_popup_finished), popup);
    g_signal_connect(menu, "deactivate", G_CALLBACK(xetal_popup_finished), popup);
    g_signal_connect(menu, "unmap", G_CALLBACK(xetal_popup_finished), popup);
    g_signal_connect(menu, "grab-broken-event", G_CALLBACK(xetal_popup_grab_broken), popup);
    g_signal_connect(menu, "destroy", G_CALLBACK(xetal_popup_destroyed), popup);
}
