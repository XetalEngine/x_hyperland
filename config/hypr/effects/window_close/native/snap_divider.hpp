// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "snap_geometry.hpp"
#include <limits>

namespace SnapGeometry {
struct ResizeTile {
    Box outer;
    Point minimum, maximum; // Decorated sizes. Zero maximum means unbounded.
};
struct TileResize {
    std::vector<Box> boxes;
    bool shared = false;
};
inline double side(Box box, bool xAxis, bool end) {
    return xAxis ? box.x + (end ? box.w : 0) : box.y + (end ? box.h : 0);
}
inline double overlap(Box a, Box b, bool xAxis) {
    return std::min(side(a,xAxis,true),side(b,xAxis,true)) - std::max(side(a,xAxis,false),side(b,xAxis,false));
}
inline void setSide(Box& box, bool xAxis, bool end, double position) {
    double& start = xAxis ? box.x : box.y;
    double& length = xAxis ? box.w : box.h;
    if (end) length = position - start;
    else { length += start - position; start = position; }
}

struct OccupiedZone { Zone zone; Box outer; };
inline Box availableRegion(Box work, Zone zone, const std::vector<OccupiedZone>& occupied) {
    const auto base=region(work,zone);
    if (!valid(base) || zone==Maximize) return base;
    for (const auto& tile : occupied) if (tile.zone==zone) return tile.outer;
    Box result=base;
    for (bool xAxis : {true,false}) for (bool end : {false,true}) {
        const double boundary=side(base,xAxis,end);
        if (boundary==side(work,xAxis,end)) continue;
        std::optional<double> position;
        for (const auto& tile : occupied) {
            const auto other=region(work,tile.zone);
            if (side(other,xAxis,!end)!=boundary || overlap(base,other,!xAxis)<=.5) continue;
            const double candidate=side(tile.outer,xAxis,!end);
            // A rectangular slot can follow one straight divider.
            if (position && std::abs(*position-candidate)>.5) { position.reset(); break; }
            position=candidate;
        }
        if (position) setSide(result,xAxis,end,*position);
    }
    return valid(result) ? result : base;
}

// The first tile owns the grab. Work from the rectangles at button-down so
// reversing the drag, including after reaching a size limit, has no drift.
inline TileResize resizeTiles(const std::vector<ResizeTile>& tiles, Box requested) {
    TileResize result;
    for (const auto& tile : tiles) result.boxes.push_back(tile.outer);
    if (tiles.empty()) return result;
    bool movedVerticalDivider = false;
    for (bool xAxis : {true,false}) {
        for (bool end : {false,true}) {
            const double boundary = side(tiles.front().outer,xAxis,end);
            setSide(result.boxes.front(),xAxis,end,side(requested,xAxis,end));
            struct Edge { size_t tile; bool end; };
            std::vector<Edge> edges{{0,end}};
            std::vector<bool> joined(tiles.size());
            joined[0] = true;
            // A full-height window opposite two quarters connects all three edges.
            // Two separate dividers that merely meet at a corner stay independent.
            for (size_t i = 0; i < edges.size(); ++i) {
                const auto from = edges[i];
                for (size_t j = 1; j < tiles.size(); ++j) {
                    if (joined[j] || std::abs(side(tiles[j].outer,xAxis,!from.end) - boundary) > .5) continue;
                    // At a four-way corner the first split can create a T junction.
                    // Use its new spans for the second split so no hole opens up.
                    const auto& a = !xAxis && movedVerticalDivider ? result.boxes[from.tile] : tiles[from.tile].outer;
                    const auto& b = !xAxis && movedVerticalDivider ? result.boxes[j] : tiles[j].outer;
                    if (overlap(a,b,!xAxis) <= .5) continue;
                    joined[j] = true;
                    edges.push_back({j,!from.end});
                }
            }
            if (edges.size() == 1) continue;
            double upper = std::numeric_limits<double>::infinity(), lower = -upper;
            for (const auto edge : edges) {
                const auto& tile = tiles[edge.tile];
                const double size = xAxis ? tile.outer.w : tile.outer.h;
                const double minimum = xAxis ? tile.minimum.x : tile.minimum.y;
                const double maximum = xAxis ? tile.maximum.x : tile.maximum.y;
                const double grow = maximum > 0 ? maximum - size : std::numeric_limits<double>::infinity();
                const double shrink = size - minimum;
                lower = std::max(lower, edge.end ? -shrink : -grow);
                upper = std::min(upper, edge.end ? grow : shrink);
            }
            const double movement = side(requested,xAxis,end) - boundary;
            if (std::abs(movement) > .01) result.shared = true;
            const double delta = lower <= upper ? std::clamp(movement,lower,upper) : 0;
            if (xAxis && std::abs(delta) > .01) movedVerticalDivider = true;
            for (const auto edge : edges)
                setSide(result.boxes[edge.tile],xAxis,edge.end,side(tiles[edge.tile].outer,xAxis,edge.end) + delta);
        }
    }
    return result;
}
}
