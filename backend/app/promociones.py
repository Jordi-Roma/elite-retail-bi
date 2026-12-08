"""Modelo financiero determinista. Los cambios de volumen son supuestos, no predicciones."""
import math


def evaluate(base, discount, volume_change, investment):
    revenue=base['revenue'];units=base['units'];margin=base['gross_margin']
    target_units=int(math.floor(units*(1+volume_change/100)+.5))
    scale=target_units/units
    new_revenue=revenue*(1-discount/100)*scale
    cost=revenue-margin if margin is not None else None
    new_cost=cost*scale if cost is not None else None
    contribution=new_revenue-new_cost-investment if new_cost is not None else None
    unit_price=revenue/units;unit_cost=cost/units if cost is not None else None
    unit_contribution=unit_price*(1-discount/100)-unit_cost if unit_cost is not None else None
    required_units=None
    required_increase=None
    if unit_contribution is not None and unit_contribution>0:
        required_units=max(0,math.ceil((margin+investment)/unit_contribution-1e-9))
        required_increase=(required_units/units-1)*100
    discount_limit=None
    if cost is not None and target_units and unit_price:
        limit=100*(1-(unit_cost+(margin+investment)/target_units)/unit_price)
        discount_limit=round(min(100,limit),4) if limit>=0 else None
    sensitivity=[]
    for change in [-25,0,10,25,50,100]:
        q=int(math.floor(units*(1+change/100)+.5));factor=q/units
        value=revenue*(1-discount/100)*factor
        c=value-cost*factor-investment if cost is not None else None
        sensitivity.append(dict(volume_change=change,units=q,contribution=round(c,2) if c is not None else None,delta=round(c-margin,2) if c is not None else None))
    return dict(base_revenue=revenue,base_margin=margin,base_units=units,unit_price=unit_price,unit_cost=unit_cost,
                scenario_revenue=round(new_revenue,2),scenario_cost=round(new_cost,2) if new_cost is not None else None,
                delta_revenue=round(new_revenue-revenue,2),scenario_units=target_units,investment=investment,
                scenario_contribution=round(contribution,2) if contribution is not None else None,
                delta_contribution=round(contribution-margin,2) if contribution is not None else None,
                contribution_per_unit=unit_contribution,required_units=required_units,break_even_volume=required_increase,
                max_discount=discount_limit,conserves_margin=contribution>=margin-1e-7 if contribution is not None else None,
                sensitivity=sensitivity,
                note='Escenario hipotético, no pronóstico. Volumen redondeado a unidades enteras; mezcla de productos y costos unitarios constantes. La contribución descuenta la inversión indicada y excluye otros gastos e impuestos. El umbral de una cartera supone mantener esa mezcla; no asigna unidades a cada SKU.')
