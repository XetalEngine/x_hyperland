#pragma once
#include <QAbstractTableModel>
#include <QHash>
#include <QJsonObject>
#include <QSortFilterProxyModel>
#include <QVector>

class ConnectionModel final : public QAbstractTableModel {
  public:
    explicit ConnectionModel(QObject *parent = nullptr);
    int rowCount(const QModelIndex &parent = {}) const override;
    int columnCount(const QModelIndex &parent = {}) const override;
    QVariant data(const QModelIndex &, int role) const override;
    QVariant headerData(int, Qt::Orientation, int role) const override;
    void updateRows(const QJsonArray &batch);
    void setPeerInfo(const QString &ip, const QString &owner, const QString &hostname);
    void clear(int capacity = 1500);
    QJsonObject flow(int row) const;
    QString searchable(int row) const;
    QStringList applications(int row) const;
    static QString field(int column);
    static bool defaultVisible(int column);

  private:
    struct Row {
        QJsonObject data;
        QString search;
        QStringList apps, paths;
    };
    QVector<Row> rows;
    int limit = 1500;
    QHash<qint64, int> positions;
    QHash<QString, QPair<QString, QString>> peers;
};

class ConnectionFilter final : public QSortFilterProxyModel {
  public:
    using QSortFilterProxyModel::QSortFilterProxyModel;
    void filter(const QString &direction, const QString &include, const QString &exclude);
    static QString applicationTerm(const QString &name);

  protected:
    bool filterAcceptsRow(int row, const QModelIndex &parent) const override;

  private:
    QString direction;
    QStringList included, excluded, excludedApps;
};
QString packetDump(const QByteArray &bytes);
