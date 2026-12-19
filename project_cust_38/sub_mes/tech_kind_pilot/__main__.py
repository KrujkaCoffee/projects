import argparse
import os
import sqlite3
from pathlib import Path

from .connector import PilotConnector


def main(argv=None):
    local_data = Path(os.environ.get('LOCALAPPDATA') or Path.home() / '.local' / 'share')
    parser = argparse.ArgumentParser(description='МЕС. Пилот техвидов и магазина техкарт.')
    parser.add_argument('--place', type=int, required=True, help='Площадка МЕС (poki).')
    parser.add_argument('--planning-db', help='Путь или алиас БД планирования. По умолчанию из МЕС.')
    parser.add_argument('--dse-db', help='Путь или алиас базы ДСЕ. По умолчанию из МЕС.')
    parser.add_argument('--shop-db', help='Путь к базе магазина техкарт. По умолчанию из МЕС.')
    parser.add_argument('--pilot-db', type=Path, default=local_data / 'MEASURE' / 'TechKindPilot' / 'pilot.sqlite3',
                        help='Отдельный файл SQLite для записей пилота.')
    args = parser.parse_args(argv)
    if args.place < 0:
        parser.error('Площадка должна быть неотрицательным числом.')

    from PyQt5.QtWidgets import QApplication, QMessageBox

    from .window import PilotWindow

    app = QApplication(['tech-kind-pilot'])
    sources = {
        'planning_db': (args.planning_db, 'DB_kplan'),
        'dse_db': (args.dse_db, 'BD_dse'),
        'shop_db': (args.shop_db, 'mag'),
    }
    try:
        if any(not value for value, _ in sources.values()):
            from project_cust_38.Cust_Functions import bdcfg

            paths = {key: value or bdcfg(alias) for key, (value, alias) in sources.items()}
        else:
            paths = {key: value for key, (value, _) in sources.items()}
        connector = PilotConnector(**paths, pilot_db=args.pilot_db, place=args.place)
        window = PilotWindow(connector)
    except (ImportError, OSError, sqlite3.Error, ValueError) as error:
        QMessageBox.critical(None, 'Пилот магазина техкарт', str(error))
        return 1
    window.show()
    return app.exec_()


if __name__ == '__main__':
    raise SystemExit(main())
