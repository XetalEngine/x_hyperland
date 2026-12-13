#pragma once
#include <QtWidgets>
#include <algorithm>

namespace XetalProton {
class IconTileDelegate final : public QStyledItemDelegate {
public:
    using QStyledItemDelegate::QStyledItemDelegate;
    void paint(QPainter *painter, const QStyleOptionViewItem &option, const QModelIndex &index) const override {
        painter->save();
        painter->setRenderHint(QPainter::Antialiasing);
        const QRect tile = option.rect.adjusted(3, 3, -3, -3);
        const bool selected = option.state.testFlag(QStyle::State_Selected);
        const bool hover = option.state.testFlag(QStyle::State_MouseOver);
        const auto accent = option.palette.highlight().color();
        QColor fill = selected || hover ? accent : option.palette.alternateBase().color();
        fill.setAlpha(selected ? 86 : hover ? 46 : 145);
        painter->setBrush(fill);
        painter->setPen(QPen(selected || hover ? accent : option.palette.mid().color(), selected ? 2 : 1));
        painter->drawRoundedRect(QRectF(tile).adjusted(1, 1, -1, -1), 7, 7);

        const auto label = index.data().toString();
        const int width = std::max(1, tile.width() - 12);
        QTextLayout layout(label, option.font);
        QTextOption wrap;
        wrap.setWrapMode(QTextOption::WrapAtWordBoundaryOrAnywhere);
        layout.setTextOption(wrap);
        layout.beginLayout();
        auto line = layout.createLine();
        if (line.isValid()) line.setLineWidth(width);
        const int firstLength = line.isValid() ? line.textLength() : 0;
        layout.endLayout();
        const bool twoLines = firstLength < label.size();
        const auto &fm = option.fontMetrics;
        const auto icon = index.data(Qt::DecorationRole).value<QIcon>();
        const QSize size = option.decorationSize;
        const int top = tile.top() + (tile.height() - size.height() - 4 - fm.height() * (twoLines ? 2 : 1)) / 2;
        icon.paint(painter, QRect(tile.center().x() - size.width() / 2, top, size.width(), size.height()));
        QRect text(tile.x() + 6, top + size.height() + 4, width, fm.height());
        painter->setPen(option.palette.text().color());
        painter->setFont(option.font);
        painter->drawText(text, Qt::AlignCenter, label.left(firstLength).trimmed());
        if (twoLines)
            painter->drawText(text.translated(0, fm.height()), Qt::AlignCenter,
                              fm.elidedText(label.mid(firstLength).trimmed(), Qt::ElideRight, width));
        painter->restore();
    }
};
}
