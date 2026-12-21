"""Uniform sheet estimates using mm, mm² and g/cm³."""
import math


def density(value):
    try:
        n = float(str(value).strip().replace(',', '.'))
        if math.isfinite(n) and n > 0:
            return n
    except ValueError:
        pass
    return None


def estimate(stats, thickness, depth, rho):
    # An explicit depth works even when the full thickness is unknown.
    cut = depth if depth is not None else thickness
    grams = stats['removed_area'] * cut * rho / 1000 if rho and cut else None
    percent = stats['removed_pct'] * cut / thickness if thickness and cut else None
    return grams, percent


def summary(stats, thickness, depth, rho, sketch):
    grams, pct = estimate(stats, thickness, depth, rho)
    lead = 'If cut through' if sketch else 'Estimated savings'
    values = []
    if grams is not None:
        values.append(('under 0.1 g' if grams < .05 else '%.1f g' % grams))
    if pct is not None:
        values.append('%.1f%% of plate mass' % pct)
    if not values:
        values.append('mass unavailable')
    lines = ['<b>'+lead+' · '+' · '.join(values)+'</b>',
             '%d pockets · %.1f%% of face area · %d key holes' %
             (stats['pockets'],stats['removed_pct'],stats['key_holes'])]
    if not thickness:
        lines.append('Plate thickness unknown. Full mass comparison unavailable.')
    if not rho:
        lines.append('Enter a positive density in Fine tune to estimate grams.')
    return '<br>'.join(lines)
