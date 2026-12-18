"""Federal + Ontario tax ESTIMATE on taxable income from verified registry rules (review only, never filed).
Applies: bracket tax, basic personal amounts, optional Canada employment amount, Ontario tax reduction,
Ontario surtax, Ontario Health Premium. Does NOT apply credits listed in tax_data_*.UNVERIFIED; results carry `limitations`."""
from dataclasses import dataclass, field
from decimal import Decimal
from app.engines.money import D, q2
from app.engines.taxrules import Registry, tax_on_raw, MissingTaxRule


@dataclass
class Estimate:
    tax_year: int
    federal_before_credits: Decimal
    federal_bpa_credit: Decimal
    federal_tax: Decimal
    ontario_basic_before_credits: Decimal
    ontario_bpa_credit: Decimal
    ontario_basic_tax: Decimal
    ontario_surtax: Decimal
    ontario_health_premium: Decimal | None
    total: Decimal | None
    sources: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    federal_other_credits: Decimal = Decimal("0.00")
    ontario_tax_reduction: Decimal = Decimal("0.00")
    ontario_tax_after_reduction: Decimal = Decimal("0.00")


def federal_bpa(net_income: Decimal, rule) -> Decimal:
    mx, mn = rule.param("max_bpa"), rule.param("min_bpa")
    s, e = rule.param("phase_start"), rule.param("phase_end")
    if net_income <= s: return mx
    if net_income >= e: return mn
    return mx - (net_income - s) / (e - s) * (mx - mn)


def health_premium(taxable: Decimal, rule) -> Decimal:
    p = rule.param
    lo, hi = p("r_low"), p("r_high")
    if taxable <= p("b0"): return Decimal(0)
    if taxable <= p("b1"): return min(p("c1"), lo * (taxable - p("b0")))
    if taxable <= p("b2"): return min(p("c2"), p("c1") + lo * (taxable - p("b1")))
    if taxable <= p("b3"): return min(p("c3"), p("c2") + hi * (taxable - p("b2")))
    if taxable <= p("b4"): return min(p("c4"), p("c3") + hi * (taxable - p("b3")))
    return min(p("c5"), p("c4") + hi * (taxable - p("b4")))


def estimate(reg: Registry, year: int, taxable_income, net_income=None, employment_income=0, ontario_dependants=0) -> Estimate:
    ti = D(taxable_income)
    ni = D(net_income) if net_income is not None else ti
    emp = D(employment_income)
    fb, fbpa = reg.get(year, "CA-FED", "brackets"), reg.get(year, "CA-FED", "basic_personal_amount")
    ob, obpa = reg.get(year, "CA-ON", "brackets"), reg.get(year, "CA-ON", "basic_personal_amount")
    sur, ohp = reg.get(year, "CA-ON", "surtax"), reg.get(year, "CA-ON", "health_premium")
    red = reg.get(year, "CA-ON", "tax_reduction")
    rules = [fb, fbpa, ob, obpa, sur, ohp, red]
    f_gross = tax_on_raw(ti, fb)
    f_cred = federal_bpa(ni, fbpa) * fbpa.param("credit_rate")
    f_other = Decimal(0)
    if emp > 0:
        cea = reg.get(year, "CA-FED", "canada_employment_amount"); rules.append(cea)
        f_other = min(emp, cea.param("amount")) * cea.param("credit_rate")
    f_net = max(f_gross - f_cred - f_other, Decimal(0))
    o_gross = tax_on_raw(ti, ob)
    o_cred = obpa.param("bpa") * obpa.param("credit_rate")
    o_basic = max(o_gross - o_cred, Decimal(0))
    allowance = D(red.param("basic")) + D(red.param("per_dependant")) * int(ontario_dependants)
    reduction = min(o_basic, max(Decimal(0), 2 * allowance - o_basic))
    o_after = o_basic - reduction
    s = (max(Decimal(0), o_after - sur.param("t1")) * sur.param("r1") + max(Decimal(0), o_after - sur.param("t2")) * sur.param("r2"))
    hp = health_premium(ti, ohp)
    total = q2(f_net) + q2(o_after) + q2(s) + q2(hp)
    lim = ["Credits other than the basic personal amount" + (" and Canada employment amount" if emp > 0 else "") + " are not applied (see tax_data UNVERIFIED list).",
           "CPP/EI tax treatment, dividend credits and deductions are not applied.", "Estimate for review, not a filed return."]
    return Estimate(year, q2(f_gross), q2(f_cred), q2(f_net), q2(o_gross), q2(o_cred), q2(o_basic), q2(s), q2(hp), total,
                    sorted({r.source_url for r in rules}), lim, q2(f_other), q2(reduction), q2(o_after))


def payroll_contributions(reg: Registry, year: int, employment_income) -> dict:
    """Employee CPP/CPP2/EI contributions (informational; excludes Quebec; multiple-employer limits not handled)."""
    r = reg.get(year, "CA-FED", "payroll_contributions"); p = r.param; e = D(employment_income)
    pensionable = max(Decimal(0), min(e, p("ympe")) - p("cpp_exemption"))
    cpp_base = min(pensionable * p("cpp_base_rate"), p("cpp_base_max"))
    cpp_add = min(pensionable * p("cpp_add_rate"), p("cpp_add_max"))
    cpp2 = min(max(Decimal(0), min(e, p("yampe")) - p("ympe")) * p("cpp2_rate"), p("cpp2_max"))
    ei = min(min(e, p("ei_max_insurable")) * p("ei_rate"), p("ei_max"))
    return {"cpp_base": q2(cpp_base), "cpp_additional": q2(cpp_add), "cpp2": q2(cpp2), "ei": q2(ei),
            "total": q2(cpp_base + cpp_add + cpp2 + ei), "source": r.source_url}
