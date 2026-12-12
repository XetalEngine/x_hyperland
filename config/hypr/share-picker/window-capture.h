// An image-copy session belongs to this client and this toplevel. Destroying
// it releases the compositor's capture state even if the application stays open.
#pragma once
#include "ext-image-copy-capture-v1-client.h"
#include "ext-image-capture-source-v1-client.h"
#include "ext-foreign-toplevel-list-v1-client.h"
#include "hyprland-toplevel-mapping-v1-client.h"
#include <list>

struct StreamConstraints {
    uint32_t width = 0, height = 0, format = UINT32_MAX;
};

struct StreamWindow {
    uint64_t address = 0;
    ext_foreign_toplevel_handle_v1* handle = nullptr;
    hyprland_toplevel_window_mapping_handle_v1* mapping = nullptr;
    ext_image_copy_capture_session_v1* session = nullptr;
    StreamConstraints next, current;
    bool closed = false, stopped = false;

    static constexpr ext_image_copy_capture_session_v1_listener constraints{
        [](void* data, auto*, uint32_t w, uint32_t h) {
            auto& value = static_cast<StreamWindow*>(data)->next;
            value.width = w; value.height = h;
        },
        [](void* data, auto*, uint32_t format) {
            auto& value = static_cast<StreamWindow*>(data)->next;
            if (imageFormat(format) != QImage::Format_Invalid && value.format == UINT32_MAX)
                value.format = format;
        },
        [](void*, auto*, wl_array*) {}, [](void*, auto*, uint32_t, wl_array*) {},
        [](void* data, auto*) {
            auto& window = *static_cast<StreamWindow*>(data);
            window.current = window.next; window.next = {};
        },
        [](void* data, auto*) { static_cast<StreamWindow*>(data)->stopped = true; }
    };

    void stop() {
        if (session) ext_image_copy_capture_session_v1_destroy(session);
        session = nullptr; next = {}; current = {};
    }
    ~StreamWindow() {
        stop();
        if (mapping) hyprland_toplevel_window_mapping_handle_v1_destroy(mapping);
        if (handle) ext_foreign_toplevel_handle_v1_destroy(handle);
    }
};

struct StreamCatalog {
    Capture& connection;
    ext_foreign_toplevel_list_v1* list = nullptr;
    hyprland_toplevel_mapping_manager_v1* mapping = nullptr;
    ext_foreign_toplevel_image_capture_source_manager_v1* sources = nullptr;
    ext_image_copy_capture_manager_v1* manager = nullptr;
    std::list<StreamWindow> windows;

    explicit StreamCatalog(Capture& connection) : connection(connection) {}
    bool supported() const { return list && mapping && sources && manager; }

    static constexpr hyprland_toplevel_window_mapping_handle_v1_listener mapped{
        [](void* data, auto*, uint32_t high, uint32_t low) {
            static_cast<StreamWindow*>(data)->address = (uint64_t(high) << 32) | low;
        },
        [](void* data, auto*) { static_cast<StreamWindow*>(data)->closed = true; }
    };
    static constexpr ext_foreign_toplevel_handle_v1_listener handleEvents{
        [](void* data, auto*) { static_cast<StreamWindow*>(data)->closed = true; },
        [](void*, auto*) {}, [](void*, auto*, const char*) {},
        [](void*, auto*, const char*) {}, [](void*, auto*, const char*) {}
    };
    static constexpr ext_foreign_toplevel_list_v1_listener listEvents{
        [](void* data, auto*, ext_foreign_toplevel_handle_v1* handle) {
            auto& catalog = *static_cast<StreamCatalog*>(data);
            if (!catalog.supported()) { ext_foreign_toplevel_handle_v1_destroy(handle); return; }
            auto& window = catalog.windows.emplace_back();
            window.handle = handle;
            ext_foreign_toplevel_handle_v1_add_listener(handle, &handleEvents, &window);
            window.mapping = hyprland_toplevel_mapping_manager_v1_get_window_for_toplevel(catalog.mapping, handle);
            hyprland_toplevel_window_mapping_handle_v1_add_listener(window.mapping, &mapped, &window);
        },
        [](void*, auto*) {}
    };
    static constexpr wl_registry_listener registryEvents{
        [](void* data, wl_registry* reg, uint32_t id, const char* name, uint32_t version) {
            auto& c = *static_cast<StreamCatalog*>(data);
            global(&c.connection, reg, id, name, version);
            if (!strcmp(name, ext_foreign_toplevel_list_v1_interface.name)) {
                c.list = static_cast<ext_foreign_toplevel_list_v1*>(wl_registry_bind(reg, id, &ext_foreign_toplevel_list_v1_interface, 1));
                ext_foreign_toplevel_list_v1_add_listener(c.list, &listEvents, &c);
            } else if (!strcmp(name, hyprland_toplevel_mapping_manager_v1_interface.name))
                c.mapping = static_cast<hyprland_toplevel_mapping_manager_v1*>(wl_registry_bind(reg, id, &hyprland_toplevel_mapping_manager_v1_interface, 1));
            else if (!strcmp(name, ext_foreign_toplevel_image_capture_source_manager_v1_interface.name))
                c.sources = static_cast<ext_foreign_toplevel_image_capture_source_manager_v1*>(wl_registry_bind(reg, id, &ext_foreign_toplevel_image_capture_source_manager_v1_interface, 1));
            else if (!strcmp(name, ext_image_copy_capture_manager_v1_interface.name))
                c.manager = static_cast<ext_image_copy_capture_manager_v1*>(wl_registry_bind(reg, id, &ext_image_copy_capture_manager_v1_interface, 1));
        }, removed
    };

    StreamWindow* prepare(uint64_t address) {
        auto it = std::find_if(windows.begin(), windows.end(), [address](auto& w) { return w.address == address && !w.closed; });
        if (it == windows.end() || it->stopped) return nullptr;
        if (!it->session) {
            auto* source = ext_foreign_toplevel_image_capture_source_manager_v1_create_source(sources, it->handle);
            it->session = ext_image_copy_capture_manager_v1_create_session(manager, source, 0);
            ext_image_copy_capture_session_v1_add_listener(it->session, &StreamWindow::constraints, &*it);
            ext_image_capture_source_v1_destroy(source);
        }
        return it->current.format != UINT32_MAX && it->current.width && it->current.height ? &*it : nullptr;
    }

    void close() {
        windows.clear();
        if (list) ext_foreign_toplevel_list_v1_destroy(list);
        if (mapping) hyprland_toplevel_mapping_manager_v1_destroy(mapping);
        if (sources) ext_foreign_toplevel_image_capture_source_manager_v1_destroy(sources);
        if (manager) ext_image_copy_capture_manager_v1_destroy(manager);
    }
};

static constexpr ext_image_copy_capture_frame_v1_listener imageFrameEvents{
    [](void* data, auto*, uint32_t transform) { static_cast<Capture*>(data)->transform = transform; },
    [](void*, auto*, int32_t, int32_t, int32_t, int32_t) {},
    [](void*, auto*, uint32_t, uint32_t, uint32_t) {},
    [](void* data, auto*) { auto& c = *static_cast<Capture*>(data); c.done = c.ready = true; },
    [](void* data, auto*, uint32_t) { static_cast<Capture*>(data)->done = true; }
};

static ext_image_copy_capture_frame_v1* captureWindow(StreamWindow& window, Capture& c, bool hasPreviousFrame) {
    c.width = window.current.width; c.height = window.current.height;
    c.format = window.current.format; c.stride = c.width * 4;
    const bool retained = hasPreviousFrame && c.buffer && c.width == c.bufferWidth &&
                          c.height == c.bufferHeight && c.format == c.bufferFormat;
    if (!ensureBuffer(c)) { c.done = true; return nullptr; }
    auto* frame = ext_image_copy_capture_session_v1_create_frame(window.session);
    ext_image_copy_capture_frame_v1_add_listener(frame, &imageFrameEvents, &c);
    ext_image_copy_capture_frame_v1_attach_buffer(frame, c.buffer);
    // A pipeline slot can have pixels from another window. Invalidate the
    // destination buffer, leaving desktop damage and output refresh alone.
    if (!retained) ext_image_copy_capture_frame_v1_damage_buffer(frame, 0, 0, c.width, c.height);
    ext_image_copy_capture_frame_v1_capture(frame);
    return frame;
}
