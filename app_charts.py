"""Komposisi dengan keterangan di luar bidang diagram."""
from app_language import format_angka


def draw_composition(axis, segments, title, background, foreground):
    axis.clear()
    axis.set_facecolor(background)
    axis.figure.set_facecolor(background)
    axis.set_title(title, loc='left', fontsize=12, color=foreground, pad=16)
    visible = [(name, value, color) for name, value, color in segments if value > 0]
    total = sum(value for _, value, _ in visible)
    if total:
        wedges, _ = axis.pie([value for _, value, _ in visible],
            colors=[color for _, _, color in visible], startangle=90, counterclock=False,
            radius=.88, wedgeprops=dict(linewidth=1.2, edgecolor=background))
        labels = [f'{name}\n{format_angka(value)} · {format_angka(value/total*100, ".1f")}%'
                  for name, value, _ in visible]
        axis.legend(wedges, labels, loc='upper center', bbox_to_anchor=(.5, -.01),
                    frameon=False, labelcolor=foreground, fontsize=10, labelspacing=1.2)
    else:
        axis.text(.5, .5, 'Belum ada data', ha='center', va='center', transform=axis.transAxes, color=foreground)
    axis.set_aspect('equal')
    axis.set_axis_off()
    axis.figure.subplots_adjust(left=.05, right=.95, top=.9, bottom=.25)
    axis.figure.canvas.draw()
