import logging
from datetime import datetime, timedelta
from math import isfinite

import plotly.graph_objects as go
import project_cust_38.Cust_Functions as F
import project_cust_38.Cust_SQLite as CSQ


logger = logging.getLogger(__name__)


def _load_direction(filename):
    data = F.open_file_c(fr"Z:\Data\gr_pad_mosh_{filename}.txt", separ="|")
    if not data or len(data) < 7 or not data[0]:
        raise ValueError('Неполная выгрузка')

    dates = [datetime.strptime(value.strip(), '%d.%m.%Y').date() for value in data[0]]
    if len(set(dates)) != len(dates):
        raise ValueError('В выгрузке повторяются даты')

    load = [float(value.replace(',', '.')) for value in data[1]]
    capacity = [float(value.replace(',', '.')) for value in data[2]]
    reserve = [float(value.replace(',', '.')) for value in data[6]]
    if not all(isfinite(value) for value in load + capacity + reserve):
        raise ValueError('В выгрузке есть некорректное число')
    return dict(zip(dates, zip(load, capacity, reserve, strict=True), strict=True))


def graf_html(poki, *, today=None):
    if today is None:
        today = datetime.strptime(F.now('%d.%m.%Y'), '%d.%m.%Y').date()
    first_day = today.replace(day=1)
    last_day = F.add_months(first_day, 5).date() - timedelta(days=1)

    directions = CSQ.custom_request_c(
        r"SRV:DB_kplan.db\\DB_kplan.db",
        'SELECT name_for_file_graf_pad_mosh FROM napravlenie WHERE val > 0 AND poki = ?',
        rez_dict=True, list_of_lists_c=[[poki]],
    )
    by_direction = []
    for direction in directions or []:
        filename = direction['name_for_file_graf_pad_mosh']
        try:
            by_direction.append(_load_direction(filename))
        except (OSError, ValueError, TypeError) as error:
            logger.warning('Не прочитана выгрузка загрузки %s для poki=%s: %s', filename, poki, error)
            by_direction = []
            break

    fig = go.Figure()
    dates = sorted(set.intersection(*(set(data) for data in by_direction))) if by_direction else []
    if dates:
        load = [round(sum(data[date][0] for data in by_direction), 2) for date in dates]
        capacity = [round(sum(data[date][1] for data in by_direction), 2) for date in dates]
        load_with_reserve = [round(sum(data[date][0] + data[date][2] for data in by_direction), 2)
                             for date in dates]
        fig.add_scatter(x=dates, y=load, name='В работе', mode='lines',
                        line=dict(color='#00866a', width=2), fill='tozeroy',
                        fillcolor='rgba(0, 134, 106, 0.18)', hovertemplate='%{y:.2f} нормо-ч')
        fig.add_scatter(x=dates, y=capacity, name='Доступная мощность', mode='lines',
                        line=dict(color='#cb4848', width=2), hovertemplate='%{y:.2f} нормо-ч')

        fig.update_layout(updatemenus=[dict(
            type='buttons', direction='right', active=0, showactive=True,
            x=0, xanchor='left', y=1.05, yanchor='bottom',
            buttons=[
                dict(label=label, method='update',
                     args=[dict(y=[values], name=[label]), {'yaxis.autorange': True}, [0]])
                for label, values in [('В работе', load), ('В работе + резерв', load_with_reserve)]
            ],
        )])

        monday = first_day - timedelta(days=first_day.weekday())
        fig.update_xaxes(type='date', range=[first_day.isoformat(), last_day.isoformat()],
                         fixedrange=False, tickmode='linear', tick0=monday.isoformat(),
                         dtick=7 * 24 * 60 * 60 * 1000, tickformat='%d.%m',
                         hoverformat='%d.%m.%Y', automargin=True)
        if dates[0] <= today <= dates[-1]:
            fig.add_vline(x=today.isoformat(), line_width=1, line_dash='dash', line_color='#58736d')
    else:
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        fig.add_annotation(text='Нет полного набора данных для графика загрузки',
                           x=0.5, y=0.5, xref='paper', yref='paper', showarrow=False)

    fig.update_layout(
        height=360, margin=dict(l=12, r=16, t=58 if dates else 14, b=14),
        yaxis=dict(title='Нормо-часы', rangemode='tozero', automargin=True, fixedrange=False),
        dragmode='zoom',
        hovermode='x unified',
        legend=dict(orientation='h', x=0, y=-0.16),
    )
    return fig.to_html(full_html=False, config=dict(
        responsive=True, displaylogo=False, scrollZoom=True, doubleClick='reset',
    ))
