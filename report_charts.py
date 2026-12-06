"""The approved report charts, populated from the active application's data."""
from pathlib import Path


def number(value):
    return f"{value:,.0f}".replace(",", ".")


def decimal(value, places=2):
    return f"{value:.{places}f}".replace(".", ",")


def value_columns(ax, names, new, removed):
    bars, labels = [], []
    for row, _ in enumerate(names):
        for offset, value, color in ((-.19, new[row], '#059669'), (.19, removed[row], '#DC2626')):
            bars.extend(ax.barh(row + offset, value, height=.32, color=color, zorder=2))
        for x, value, color in ((1.045, new[row], '#059669'), (1.235, removed[row], '#DC2626')):
            labels.append(ax.text(x, row, number(value), transform=ax.get_yaxis_transform(),
                                  ha='left', va='center', fontsize=9, color=color, clip_on=False))
    for x, title, color in ((1.045, 'Baru', '#059669'), (1.235, 'TMS', '#DC2626')):
        labels.append(ax.text(x, 1.025, title, transform=ax.transAxes, ha='left', va='bottom',
                              fontsize=8.7, color=color, clip_on=False))
    ax.set_yticks(range(len(names)), names, fontsize=9.2)
    ax.invert_yaxis()
    ax.set_xlim(0, max([*new, *removed, 1]) * 1.08)
    return bars, labels


def check_labels(fig, bars, labels):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    boxes = [item.get_window_extent(renderer).expanded(1.03, 1.08) for item in labels]
    bar_boxes = [item.get_window_extent(renderer) for item in bars]
    for i, box in enumerate(boxes):
        if any(box.overlaps(other) for other in boxes[i + 1:] + bar_boxes):
            raise ValueError('Angka grafik bertumpuk. Periksa ukuran angka sebelum mengekspor.')
    return {'value_labels': len(labels) - 2, 'bars': len(bars), 'collisions': 0}


def generate_charts(summary, volatility, folder, *, visual=False, history=(), projection=None):
    import matplotlib as mpl
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter

    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    blue, ink = '#2563EB', '#102A53'

    def plot(height):
        fig = Figure(figsize=(6.25 if visual else 6.7, height), dpi=180)
        FigureCanvasAgg(fig)
        ax = fig.add_subplot()
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.grid(axis='x', color='#E8ECF1', linewidth=.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=6)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: number(value)))
        return fig, ax

    def save(fig, key):
        target = folder / f'{key}.png'
        fig.savefig(target, dpi=240, bbox_inches='tight', pad_inches=.06, facecolor='white')
        paths[key] = target.as_uri()
        fig.clear()

    def horizontal(key, names, values, height, *, colors=None, percentages=False, reference=None, annotations=None):
        fig, ax = plot(height)
        limit = max([*values, 1]) * (1.34 if annotations else 1.20)
        for i, value in enumerate(values):
            ax.barh(i, value, height=.55, color=colors[i] if colors else blue)
            label = annotations[i] if annotations else (decimal(value) + '%' if percentages else number(value))
            ax.text(value + limit * .015, i, label, va='center', fontsize=9.3, color=ink)
        ax.set_yticks(range(len(names)), names, fontsize=9.3)
        ax.invert_yaxis()
        ax.set_xlim(0, limit)
        if percentages:
            ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: decimal(value, 1)))
        if reference is not None:
            ax.axvline(reference, color=ink, linestyle='--', linewidth=1)
        fig.subplots_adjust(left=.25, right=.98, bottom=.17, top=.98)
        if not values or not any(values):
            ax.text(.5, .5, 'Belum ada data yang tercatat', transform=ax.transAxes, ha='center', color=ink)
        save(fig, key)

    with mpl.rc_context({'font.family': 'DejaVu Sans', 'font.size': 9.5,
                         'axes.edgecolor': '#D9E0E8', 'text.color': ink,
                         'xtick.color': '#526071', 'ytick.color': ink}):
        rows = sorted(summary['per_kec'].items(), key=lambda item: max(item[1]['total_baru'], item[1]['tms_sum']), reverse=True)
        fig, ax = plot(3.65 if visual else 3.75)
        bars, labels = value_columns(ax, [name.title() for name, _ in rows],
                                     [row['total_baru'] for _, row in rows], [row['tms_sum'] for _, row in rows])
        ax.set_xlabel('Jumlah pemilih', fontsize=9, labelpad=8)
        fig.subplots_adjust(left=.25, right=.78, bottom=.14, top=.94)
        paths['label_check'] = check_labels(fig, bars, labels)
        save(fig, 'mutasi')

        reason_names = ['Meninggal', 'Ganda', 'Di bawah umur', 'Pindah tempat tinggal',
                        'Warga negara asing', 'Anggota TNI', 'Anggota Polri', 'TPS tidak sesuai']
        reasons = sorted([(name, value) for name, value in zip(reason_names, summary['tot_tms_cats'][:8]) if value > 0],
                         key=lambda item: item[1], reverse=True)
        total = max(1, summary['tot_tms'])
        horizontal('alasan', [name for name, _ in reasons], [value for _, value in reasons],
                   max(1.25, len(reasons) * .4), annotations=[f'{number(value)} / {decimal(value / total * 100, 1)}%' for _, value in reasons])
        ranked = sorted(volatility.items(), key=lambda item: item[1]['churn_rate'], reverse=True)
        gross = summary['tot_baru'] + summary['tot_tms']
        horizontal('wilayah', [name.title() for name, _ in ranked], [row['churn_rate'] for _, row in ranked], 3.9,
                   colors=[row['color'] for _, row in ranked], percentages=True,
                   reference=gross / summary['tot_kpu'] * 100 if summary['tot_kpu'] else None)
        horizontal('disabilitas', ['Fisik', 'Intelektual', 'Mental', 'Wicara', 'Rungu', 'Netra'],
                   summary['tot_dis_cats'][:6], 1.7)

        if len(history) >= 2:
            fig, ax = plot(3.2)
            quarters = [row['sort_key'][0] * 4 + (row['sort_key'][1] - 1) // 3 for row in history]
            positions = [quarter - quarters[0] for quarter in quarters]
            values = [row['total_kpu'] for row in history]
            for i in range(len(history) - 1):
                if positions[i + 1] - positions[i] == 1:
                    ax.plot(positions[i:i + 2], values[i:i + 2], color=blue, linewidth=2)
            ax.scatter(positions, values, color=blue, label='Jumlah tercatat', zorder=3)
            ticks = list(range(positions[-1] + 1))
            labels = [f'TW {q % 4 + 1}\n{q // 4}' + ('\n(jeda)' if q not in quarters else '')
                      for q in range(quarters[0], quarters[-1] + 1)]
            if projection:
                lower1, middle1, upper1, lower2, middle2, upper2 = projection
                xs = [positions[-1], positions[-1] + 1, positions[-1] + 2]
                ax.fill_between(xs, [values[-1], lower1, lower2], [values[-1], upper1, upper2], color='#94A3B8', alpha=.15)
                for series, color, title in (([values[-1], middle1, middle2], '#7C3AED', 'Perkiraan tengah'),
                                             ([values[-1], lower1, lower2], '#DC2626', 'Perkiraan bawah'),
                                             ([values[-1], upper1, upper2], '#059669', 'Perkiraan atas')):
                    ax.plot(xs, series, color=color, linestyle='--', marker='o', markersize=4, label=title)
                ticks += [positions[-1] + 1, positions[-1] + 2]
                labels += ['Berikutnya', 'Dua triwulan\nberikutnya']
            ax.set_xticks(ticks, labels, fontsize=8.3)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: number(value)))
            ax.grid(axis='y', color='#E8ECF1')
            ax.legend(loc='best', fontsize=8.5, frameon=False)
            fig.subplots_adjust(left=.13, right=.98, top=.98, bottom=.24)
            save(fig, 'riwayat')
    return paths
