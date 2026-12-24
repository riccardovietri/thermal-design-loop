"""Typed, JSON-serialisable inputs and outputs shared by the tools, and the checks on them at the solver boundary."""
import math
from dataclasses import asdict, dataclass
from numbers import Real

RE_LAMINAR_LIMIT = 2000.0


def require_positive(**values) -> None:
    """Raise ValueError naming the first value that is not a finite positive number."""
    for name, v in values.items():
        if not (isinstance(v, Real) and math.isfinite(v) and v > 0):
            raise ValueError(f"{name} must be a finite positive number, got {v!r}")


@dataclass(frozen=True)
class Fluid:
    name: str
    temp_c: float
    rho: float  # kg/m3
    cp: float  # J/kg.K
    k: float  # W/m.K
    mu: float  # Pa.s


@dataclass(frozen=True)
class Requirements:
    heat_load_w: float
    footprint_width_m: float
    flow_length_m: float
    base_thickness_m: float
    solid_k: float
    inlet_temp_c: float
    dp_budget_pa: float
    coolant: str
    r_th_threshold_k_per_w: float | None = None  # must meet (SPEC Amendment 3)
    r_th_objective_k_per_w: float | None = None  # want
    marginal_return_cutoff: float = 0.25
    min_dp_ratio: float = 1.10  # selection-rule guard (SPEC Amendment 4)


@dataclass(frozen=True)
class Design:
    w_ch_m: float
    t_fin_m: float
    h_fin_m: float
    flow_lpm: float

    @property
    def design_id(self) -> str:
        return f"w{self.w_ch_m*1e6:04.0f}_t{self.t_fin_m*1e6:04.0f}_h{self.h_fin_m*1e6:04.0f}_q{self.flow_lpm*100:03.0f}"

    def n_channels(self, footprint_width_m: float) -> int:
        return int((footprint_width_m + 1e-12) // (self.w_ch_m + self.t_fin_m))


@dataclass(frozen=True)
class MeshInfo:
    path: str
    n_nodes: int
    n_elements: int
    n_fluid_elements: int
    min_quality_sicn: float
    mean_quality_sicn: float
    size_m: float


@dataclass(frozen=True)
class CfdResult:
    design_id: str
    n_channels: int
    reynolds: float
    dp_pa: float
    pump_power_w: float
    f_re_fanning: float
    nu_eff: float
    r_th_k_per_w: float
    r_th_max_k_per_w: float
    base_avg_temp_c: float
    base_max_temp_c: float
    coolant_rise_k: float
    energy_residual_rel: float
    n_dofs: int
    linear_residual_rel: float = 0.0
    base_flux_error_rel: float = 0.0


def to_dict(obj) -> dict:
    return asdict(obj)


def check_inputs(design: Design, req: Requirements, fluid: Fluid) -> None:
    """Raise ValueError unless the case is physically possible: positive sizes, flow, heat and properties, and a channel that fits."""
    require_positive(w_ch_m=design.w_ch_m, t_fin_m=design.t_fin_m, h_fin_m=design.h_fin_m, flow_lpm=design.flow_lpm,
                     heat_load_w=req.heat_load_w, footprint_width_m=req.footprint_width_m, flow_length_m=req.flow_length_m,
                     base_thickness_m=req.base_thickness_m, solid_k=req.solid_k, rho=fluid.rho, cp=fluid.cp, k=fluid.k, mu=fluid.mu)
    if not (isinstance(req.inlet_temp_c, Real) and math.isfinite(req.inlet_temp_c)):
        raise ValueError(f"inlet_temp_c must be a finite number, got {req.inlet_temp_c!r}")
    if design.n_channels(req.footprint_width_m) < 1:
        raise ValueError(f"no channel fits: pitch {1e3 * (design.w_ch_m + design.t_fin_m):g} mm is wider than the "
                         f"{1e3 * req.footprint_width_m:g} mm footprint")


def check_unique_ids(designs) -> None:
    """Raise ValueError if two different designs round to one design_id: they would overwrite each other's run directory."""
    seen = {}
    for d in designs:
        other = seen.setdefault(d.design_id, d)
        if other != d:
            raise ValueError(f"two different designs share the identifier {d.design_id} (sizes are rounded to 1 µm and flow to "
                             f"0.01 LPM): {other} and {d}")


@dataclass(frozen=True)
class DesignSpace:
    w_ch_m: tuple[float, ...]
    t_fin_m: tuple[float, ...]
    h_fin_m: tuple[float, ...]
    flow_lpm: tuple[float, ...]
    min_feature_m: float
    max_aspect_ratio: float


@dataclass(frozen=True)
class Screen1DResult:
    design: Design
    n_channels: int
    reynolds: float
    dp_pa: float
    r_th_k_per_w: float
    r_th_max_k_per_w: float
    r_base: float
    r_conv: float
    r_caloric: float
    fin_efficiency: float
    nusselt: float
    f_re_fanning: float
    feasible: bool
    violations: tuple[str, ...]


@dataclass(frozen=True)
class Screen1DEntranceResult(Screen1DResult):
    """Screen1DResult with developing-flow and inlet/outlet terms (`analyze_1d(..., entrance_effects=True)`).

    dp_pa is the channel-core pressure drop with hydrodynamically developing flow; r_th_k_per_w uses the simultaneously
    developing (combined-entry) heat transfer, and r_th_max_k_per_w the local h at the outlet, where the base is hottest.
    The fully developed values and each contribution are kept separately;
    inlet/outlet losses are in dp_inlet_outlet_pa and are not added to dp_pa.
    """
    dp_fully_developed_pa: float = 0.0
    dp_hydrodynamic_entrance_pa: float = 0.0  # extra core pressure drop of developing flow, K(inf) rho U^2 / 2
    dp_inlet_outlet_pa: float = 0.0  # abrupt contraction + abrupt expansion; reported separately, not in dp_pa
    r_th_fully_developed_k_per_w: float = 0.0
    r_th_thermal_entrance_k_per_w: float = 0.0  # thermal entrance only (Graetz: developed velocity)
    nusselt_fully_developed: float = 0.0
    nu_factor_thermal: float = 1.0  # effective h / developed h, thermal entrance only
    nu_factor_combined: float = 1.0  # effective h / developed h, simultaneously developing
    dp_factor: float = 1.0  # core dp with developing flow / fully developed core dp
    k_incremental: float = 0.0  # K(inf) used for the hydrodynamic entrance
    dynamic_pressure_pa: float = 0.0  # rho U^2 / 2 at the channel mean velocity
    k_contraction: float = 0.0
    k_expansion: float = 0.0
    sigma: float = 0.0  # free-flow / frontal area, w / (w + t)
    x_star: float = 0.0  # L / (Dh Re Pr)
    l_plus_dh: float = 0.0  # L / (Dh Re)
