import html
from typing import Any

import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go
except ModuleNotFoundError:
    st.error("缺少 Plotly 组件，请先运行：pip install -r tstru_requirements.txt")
    st.stop()


st.set_page_config(
    page_title="建筑结构健康多层级集成评价系统",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


FLOORS = ["一层", "二层", "三层"]
FLOOR_NUMBER = {"一层": 1, "二层": 2, "三层": 3}
FLOOR_HEIGHT = 3.6
GRID_X = [0.0, 8.0, 16.0]
GRID_Y = [0.0, 12.0]
HEALTH_COLORS = {"安全": "#25B47E", "关注": "#F2B134", "风险": "#E55353"}


def health_level(shi: float) -> str:
    if shi >= 90:
        return "安全"
    if shi >= 70:
        return "关注"
    return "风险"


def health_icon(level: str) -> str:
    return {"安全": "🟢", "关注": "🟡", "风险": "🔴"}[level]


def factors_for(component_type: str, shi: float) -> list[str]:
    factor_map = {
        "钢筋混凝土梁": ["梁端裂缝发展", "跨中挠度变化", "受力区应变响应"],
        "钢筋混凝土柱": ["轴压与偏心响应", "柱脚应变变化", "混凝土耐久性"],
        "楼板": ["板面裂缝分布", "局部振动响应", "使用荷载变化"],
    }
    factors = factor_map[component_type].copy()
    if shi < 70:
        factors[0] += "（异常）"
    elif shi < 90:
        factors[0] += "（持续关注）"
    return factors


def advice_for(component_type: str, shi: float) -> str:
    if shi < 70:
        if component_type == "楼板":
            return "优先开展现场复核，限制异常区域活荷载，并评估局部修复措施。"
        return "立即安排专项检测，复核承载性能，必要时采取临时支护与加固措施。"
    if shi < 90:
        return "提高巡检与监测频次，建立裂缝、挠度和应变的连续趋势档案。"
    return "维持常规监测与周期性巡检，持续校核传感器数据有效性。"


def build_component_database() -> pd.DataFrame:
    # 少量风险、部分关注，其余安全，体现“整体安全、局部薄弱”。
    shi_overrides = {
        "C1-04": 84,
        "B1-03": 88,
        "SL1-02": 86,
        "C2-03": 82,
        "B2-02": 76,
        "B2-04": 64,
        "SL2-01": 87,
        "C3-05": 68,
        "B3-01": 85,
        "B3-05": 79,
        "SL3-02": 88,
    }
    safe_values = [96, 94, 93, 95, 91, 92, 97, 93, 95, 94, 92, 96, 91]
    records: list[dict[str, Any]] = []

    for floor_name in FLOORS:
        floor = FLOOR_NUMBER[floor_name]
        z_bottom = (floor - 1) * FLOOR_HEIGHT
        z_top = floor * FLOOR_HEIGHT
        safe_cursor = 0

        # 3×2 柱网：六根柱贯通本层。
        for index, (x, y) in enumerate(
            [(x, y) for y in GRID_Y for x in GRID_X], start=1
        ):
            component_id = f"C{floor}-{index:02d}"
            shi = shi_overrides.get(component_id, safe_values[safe_cursor % len(safe_values)])
            safe_cursor += 1
            records.append(
                {
                    "构件编号": component_id,
                    "构件类型": "钢筋混凝土柱",
                    "所在楼层": floor_name,
                    "空间位置": f"{chr(65 + index - 1)}轴柱位（X={x:.0f}m，Y={y:.0f}m）",
                    "SHI健康指数": shi,
                    "原始权重": 1.35,
                    "几何类型": "column",
                    "坐标": (x, y, z_bottom, x, y, z_top),
                }
            )

        # 两条纵向框架梁 + 三条横向框架梁。
        beam_lines = [
            (0, 0, z_top, 16, 0, z_top),
            (0, 12, z_top, 16, 12, z_top),
            (0, 0, z_top, 0, 12, z_top),
            (8, 0, z_top, 8, 12, z_top),
            (16, 0, z_top, 16, 12, z_top),
        ]
        for index, coords in enumerate(beam_lines, start=1):
            component_id = f"B{floor}-{index:02d}"
            shi = shi_overrides.get(component_id, safe_values[safe_cursor % len(safe_values)])
            safe_cursor += 1
            orientation = "东西向" if index <= 2 else "南北向"
            records.append(
                {
                    "构件编号": component_id,
                    "构件类型": "钢筋混凝土梁",
                    "所在楼层": floor_name,
                    "空间位置": f"{orientation}框架梁（标高 {z_top:.1f}m）",
                    "SHI健康指数": shi,
                    "原始权重": 1.20,
                    "几何类型": "beam",
                    "坐标": coords,
                }
            )

        # 两个 8m×12m 教室楼板分区。
        for index, (x0, x1) in enumerate([(0, 8), (8, 16)], start=1):
            component_id = f"SL{floor}-{index:02d}"
            shi = shi_overrides.get(component_id, safe_values[safe_cursor % len(safe_values)])
            safe_cursor += 1
            records.append(
                {
                    "构件编号": component_id,
                    "构件类型": "楼板",
                    "所在楼层": floor_name,
                    "空间位置": f"{index}号教学分区（X={x0}–{x1}m）",
                    "SHI健康指数": shi,
                    "原始权重": 0.72,
                    "几何类型": "slab",
                    "坐标": (x0, 0, z_top - 0.12, x1, 12, z_top - 0.12),
                }
            )

    frame = pd.DataFrame(records)
    frame["重要性权重"] = frame["原始权重"] / frame["原始权重"].sum()
    frame["风险等级"] = frame["SHI健康指数"].map(health_level)
    frame["主要影响因素"] = frame.apply(
        lambda row: factors_for(row["构件类型"], row["SHI健康指数"]), axis=1
    )
    frame["工程建议"] = frame.apply(
        lambda row: advice_for(row["构件类型"], row["SHI健康指数"]), axis=1
    )
    return frame


def apply_health_updates(base: pd.DataFrame, editor: pd.DataFrame) -> pd.DataFrame:
    updated = base.copy()
    shi_map = editor.set_index("构件编号")["SHI健康指数"].to_dict()
    updated["SHI健康指数"] = updated["构件编号"].map(shi_map).fillna(
        updated["SHI健康指数"]
    )
    updated["SHI健康指数"] = pd.to_numeric(
        updated["SHI健康指数"], errors="coerce"
    ).fillna(0).clip(0, 100)
    updated["风险等级"] = updated["SHI健康指数"].map(health_level)
    updated["主要影响因素"] = updated.apply(
        lambda row: factors_for(row["构件类型"], row["SHI健康指数"]), axis=1
    )
    updated["工程建议"] = updated.apply(
        lambda row: advice_for(row["构件类型"], row["SHI健康指数"]), axis=1
    )
    return updated


def floor_health_index(frame: pd.DataFrame, floor: str) -> float:
    subset = frame[frame["所在楼层"] == floor]
    return float(
        (subset["SHI健康指数"] * subset["重要性权重"]).sum()
        / subset["重要性权重"].sum()
    )


def controlled_overall_status(overall_shi: float, frame: pd.DataFrame) -> tuple[str, str]:
    nominal = health_level(overall_shi)
    critical_risk = frame[
        frame["构件类型"].isin(["钢筋混凝土梁", "钢筋混凝土柱"])
        & (frame["SHI健康指数"] < 70)
    ]
    if critical_risk.empty:
        return nominal, "综合指数判定"
    if critical_risk["SHI健康指数"].min() < 60:
        return "风险", "关键构件控制降级"
    if nominal == "安全":
        return "关注", "关键构件控制降级"
    return nominal, "关键构件控制复核"


def cuboid_geometry(
    bounds: tuple[float, float, float, float, float, float]
) -> tuple[list[float], list[float], list[float], list[int], list[int], list[int]]:
    """Return eight vertices and twelve triangular faces for a solid cuboid."""
    x0, x1, y0, y1, z0, z1 = bounds
    x = [x0, x1, x1, x0, x0, x1, x1, x0]
    y = [y0, y0, y1, y1, y0, y0, y1, y1]
    z = [z0, z0, z0, z0, z1, z1, z1, z1]
    i = [0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3]
    j = [1, 2, 6, 7, 1, 5, 2, 6, 3, 7, 0, 4]
    k = [2, 3, 5, 6, 5, 4, 6, 5, 7, 6, 4, 7]
    return x, y, z, i, j, k


def combine_cuboids(
    bounds_list: list[tuple[float, float, float, float, float, float]]
) -> tuple[list[float], list[float], list[float], list[int], list[int], list[int]]:
    all_x: list[float] = []
    all_y: list[float] = []
    all_z: list[float] = []
    all_i: list[int] = []
    all_j: list[int] = []
    all_k: list[int] = []
    for bounds in bounds_list:
        x, y, z, i, j, k = cuboid_geometry(bounds)
        offset = len(all_x)
        all_x.extend(x)
        all_y.extend(y)
        all_z.extend(z)
        all_i.extend(value + offset for value in i)
        all_j.extend(value + offset for value in j)
        all_k.extend(value + offset for value in k)
    return all_x, all_y, all_z, all_i, all_j, all_k


def add_context_solids(
    figure: go.Figure,
    bounds_list: list[tuple[float, float, float, float, float, float]],
    color: str,
    opacity: float,
    name: str,
) -> None:
    x, y, z, i, j, k = combine_cuboids(bounds_list)
    figure.add_trace(
        go.Mesh3d(
            x=x,
            y=y,
            z=z,
            i=i,
            j=j,
            k=k,
            color=color,
            opacity=opacity,
            flatshading=True,
            lighting={"ambient": 0.72, "diffuse": 0.65, "specular": 0.2, "roughness": 0.72},
            lightposition={"x": -80, "y": -120, "z": 180},
            hoverinfo="skip",
            showscale=False,
            showlegend=False,
            name=name,
        )
    )


def component_bounds(row: pd.Series) -> tuple[float, float, float, float, float, float]:
    x0, y0, z0, x1, y1, z1 = row["坐标"]
    geometry_type = row["几何类型"]
    if geometry_type == "column":
        return (x0 - 0.25, x0 + 0.25, y0 - 0.25, y0 + 0.25, z0, z1)
    if geometry_type == "beam":
        if abs(x1 - x0) >= abs(y1 - y0):
            return (min(x0, x1), max(x0, x1), y0 - 0.22, y0 + 0.22, z0 - 0.58, z0 - 0.12)
        return (x0 - 0.22, x0 + 0.22, min(y0, y1), max(y0, y1), z0 - 0.58, z0 - 0.12)
    return (min(x0, x1) + 0.04, max(x0, x1) - 0.04, min(y0, y1) + 0.04, max(y0, y1) - 0.04, z0 - 0.09, z0 + 0.09)


def component_center(row: pd.Series) -> tuple[float, float, float]:
    x0, x1, y0, y1, z0, z1 = component_bounds(row)
    return ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)


def add_solid_component(
    figure: go.Figure, row: pd.Series, selected_floor: str, selected_id: str
) -> None:
    component_id = row["构件编号"]
    selected = component_id == selected_id
    active_floor = row["所在楼层"] == selected_floor
    color = "#1677FF" if selected else HEALTH_COLORS[row["风险等级"]]
    if selected:
        opacity = 1.0
    elif active_floor:
        opacity = 0.88 if row["几何类型"] != "slab" else 0.62
    else:
        opacity = 0.19 if row["几何类型"] != "slab" else 0.10
    x, y, z, i, j, k = cuboid_geometry(component_bounds(row))
    figure.add_trace(
        go.Mesh3d(
            x=x,
            y=y,
            z=z,
            i=i,
            j=j,
            k=k,
            color=color,
            opacity=opacity,
            flatshading=False,
            lighting={
                "ambient": 0.42,
                "diffuse": 0.88,
                "specular": 0.42 if selected else 0.25,
                "roughness": 0.38 if selected else 0.58,
                "fresnel": 0.16,
            },
            lightposition={"x": -90, "y": -140, "z": 220},
            customdata=[[component_id]] * 8,
            hovertemplate=(
                f"<b>{component_id}</b><br>{row['构件类型']} · {row['所在楼层']}<br>"
                f"SHI：{row['SHI健康指数']:.0f}<br>状态：{row['风险等级']}"
                "<extra>结构构件</extra>"
            ),
            showscale=False,
            showlegend=False,
            name=component_id,
        )
    )


def add_building_envelope(figure: go.Figure) -> None:
    wall_bands: list[tuple[float, float, float, float, float, float]] = []
    glass_panels: list[tuple[float, float, float, float, float, float]] = []
    stair_steps: list[tuple[float, float, float, float, float, float]] = []
    for floor in range(1, 4):
        z0 = (floor - 1) * FLOOR_HEIGHT
        z1 = floor * FLOOR_HEIGHT
        # 每层外墙腰线形成清晰的楼层边界，同时保留大面积窗洞。
        wall_bands.extend(
            [
                (-0.18, 16.18, -0.18, 0.12, z0, z0 + 0.52),
                (-0.18, 16.18, 11.88, 12.18, z0, z0 + 0.52),
                (-0.18, 0.12, 0.12, 11.88, z0, z0 + 0.52),
                (15.88, 16.18, 0.12, 11.88, z0, z0 + 0.52),
            ]
        )
        # 南北立面各两个教室窗带，东西侧各两个窄窗带。
        for x0, x1 in [(0.65, 7.35), (8.65, 15.35)]:
            glass_panels.extend(
                [
                    (x0, x1, -0.10, -0.02, z0 + 0.88, z0 + 2.88),
                    (x0, x1, 12.02, 12.10, z0 + 0.88, z0 + 2.88),
                ]
            )
        for y0, y1 in [(0.65, 5.35), (6.65, 11.35)]:
            glass_panels.extend(
                [
                    (-0.10, -0.02, y0, y1, z0 + 0.88, z0 + 2.88),
                    (16.02, 16.10, y0, y1, z0 + 0.88, z0 + 2.88),
                ]
            )
        # 中部楼梯间采用实体踏步，形成垂直交通空间。
        for step in range(9):
            step_y0 = 3.80 + step * 0.42
            step_z = z0 + 0.24 + step * 0.34
            stair_steps.append((7.05, 8.95, step_y0, step_y0 + 0.42, step_z, step_z + 0.14))

    add_context_solids(
        figure,
        [(-1.0, 17.0, -1.0, 13.0, -0.30, -0.04)],
        "#B7C3CF",
        0.46,
        "建筑基座",
    )
    add_context_solids(figure, wall_bands, "#D8E0E7", 0.24, "半透明外墙")
    add_context_solids(figure, glass_panels, "#74B9E6", 0.16, "立面窗洞")
    add_context_solids(figure, stair_steps, "#8998A6", 0.52, "楼梯")
    # 屋面女儿墙强调完整建筑轮廓。
    add_context_solids(
        figure,
        [
            (-0.18, 16.18, -0.18, 0.12, 10.80, 11.20),
            (-0.18, 16.18, 11.88, 12.18, 10.80, 11.20),
            (-0.18, 0.12, 0.12, 11.88, 10.80, 11.20),
            (15.88, 16.18, 0.12, 11.88, 10.80, 11.20),
        ],
        "#C9D3DC",
        0.38,
        "屋面轮廓",
    )


def add_model_labels(
    figure: go.Figure, frame: pd.DataFrame, floor_name: str, selected_id: str
) -> None:
    active = frame[frame["所在楼层"] == floor_name]
    centers = [component_center(row) for _, row in active.iterrows()]
    labels = active["构件编号"].tolist()
    colors = [
        "#1677FF" if row["构件编号"] == selected_id else HEALTH_COLORS[row["风险等级"]]
        for _, row in active.iterrows()
    ]
    sizes = [11 if component_id == selected_id else 6 for component_id in labels]
    figure.add_trace(
        go.Scatter3d(
            x=[center[0] for center in centers],
            y=[center[1] for center in centers],
            z=[center[2] for center in centers],
            mode="markers+text",
            text=labels,
            textposition="top center",
            textfont={"size": 9, "color": "#244866"},
            marker={
                "size": sizes,
                "color": colors,
                "opacity": 0.96,
                "line": {"color": "white", "width": 1.5},
            },
            customdata=[[component_id] for component_id in labels],
            hovertemplate="<b>%{customdata[0]}</b><br>点击查看构件健康信息<extra></extra>",
            showlegend=False,
            name="构件标签",
        )
    )
    floor_labels = [("一层", "01F · 一层", 1.8), ("二层", "02F · 二层", 5.4), ("三层", "03F · 三层", 9.0)]
    for label_floor, label_text, label_z in floor_labels:
        active_label = label_floor == floor_name
        figure.add_trace(
            go.Scatter3d(
                x=[-1.15],
                y=[0.0],
                z=[label_z],
                mode="markers+text",
                text=[label_text],
                textposition="middle left",
                textfont={"size": 13 if active_label else 10, "color": "#1769E0" if active_label else "#6C8398"},
                marker={"size": 6 if active_label else 3, "color": "#1769E0" if active_label else "#8EA1B2"},
                hoverinfo="skip",
                showlegend=False,
            )
        )


def build_floor_model(
    frame: pd.DataFrame, floor_name: str, selected_id: str
) -> go.Figure:
    figure = go.Figure()
    add_building_envelope(figure)

    # 全楼实体同时显示；当前楼层为主色，其他楼层退为半透明上下文。
    geometry_order = ["slab", "column", "beam"]
    for geometry_type in geometry_order:
        for _, row in frame[frame["几何类型"] == geometry_type].iterrows():
            add_solid_component(figure, row, floor_name, selected_id)
    add_model_labels(figure, frame, floor_name, selected_id)

    # 45° BIM 斜视角：同时观察南立面、东侧立面和三层高度关系。
    figure.update_layout(
        height=690,
        margin={"l": 0, "r": 0, "t": 18, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel={"bgcolor": "white", "font": {"color": "#193B5B", "size": 13}},
        scene={
            "bgcolor": "#EEF5FA",
            "xaxis": {"visible": False, "range": [-2.6, 18.2]},
            "yaxis": {"visible": False, "range": [-2.0, 14.0]},
            "zaxis": {"visible": False, "range": [-0.45, 11.65]},
            "aspectmode": "manual",
            "aspectratio": {"x": 1.48, "y": 1.12, "z": 1.08},
            "camera": {
                "eye": {"x": 1.62, "y": -1.72, "z": 1.18},
                "center": {"x": 0.0, "y": 0.0, "z": -0.05},
                "projection": {"type": "perspective"},
            },
        },
        clickmode="event+select",
        dragmode="orbit",
        uirevision=f"tstru-building-{floor_name}",
    )
    return figure


def extract_selected_component(event: Any) -> str | None:
    try:
        points = event.selection.points
    except (AttributeError, KeyError, TypeError):
        return None
    if not points:
        return None
    customdata = points[-1].get("customdata")
    if isinstance(customdata, (list, tuple)) and customdata:
        return str(customdata[0])
    if isinstance(customdata, str):
        return customdata
    return None


def metric_card(title: str, value: float, status: str, note: str) -> str:
    color = HEALTH_COLORS[status]
    return f"""
    <div class="metric-card">
      <div class="metric-line" style="background:{color}"></div>
      <div class="metric-label">{html.escape(title)}</div>
      <div class="metric-value">{value:.1f}</div>
      <div class="metric-foot"><span style="color:{color};background:{color}16">{status}</span>{html.escape(note)}</div>
    </div>
    """


def section_header(number: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="section-head">
          <div class="section-no">{number}</div>
          <div><div class="section-title">{title}</div><div class="section-sub">{subtitle}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


st.markdown(
    """
    <style>
    :root{--blue:#1769E0;--deep:#123B66;--muted:#6B7F94;--line:#E2EBF4;--soft:#F5F9FD}
    .stApp{background:#fff;color:#17324D}.block-container{max-width:1320px;padding-top:2rem;padding-bottom:4rem}
    #MainMenu,footer,header{visibility:hidden}.hero{position:relative;overflow:hidden;padding:34px 38px;border:1px solid #DDE9F7;border-radius:22px;background:linear-gradient(120deg,#F5FAFF,#fff 60%,#EAF4FF);box-shadow:0 16px 44px rgba(29,89,155,.08);margin-bottom:26px}.hero:after{content:"";position:absolute;width:250px;height:250px;right:-80px;top:-125px;border-radius:50%;border:40px solid rgba(23,105,224,.07)}.kicker{color:var(--blue);font-size:11px;font-weight:850;letter-spacing:.17em}.hero h1{color:var(--deep);font-size:clamp(27px,3vw,42px);margin:8px 0 9px;font-weight:850}.hero p{color:#58728C;font-size:17px;margin:0}.flow{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin-top:21px}.flow span{background:#fff;border:1px solid #DCE8F4;border-radius:9px;padding:7px 12px;color:#2F577A;font-size:12px;font-weight:700}.flow b{color:#70A6D9}
    .section-head{display:flex;gap:14px;align-items:center;margin:34px 0 15px}.section-no{width:36px;height:36px;border-radius:11px;color:#fff;background:var(--blue);display:flex;align-items:center;justify-content:center;font-weight:800;box-shadow:0 7px 16px rgba(23,105,224,.22)}.section-title{font-size:22px;color:var(--deep);font-weight:820}.section-sub{color:var(--muted);font-size:13px;margin-top:2px}
    .db-summary{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:15px}.mini-stat{background:var(--soft);border:1px solid var(--line);border-radius:12px;padding:13px 15px}.mini-stat b{color:var(--deep);font-size:21px}.mini-stat span{display:block;color:var(--muted);font-size:12px;margin-top:2px}.metric-card{min-height:157px;background:#fff;border:1px solid var(--line);border-radius:16px;padding:21px;box-shadow:0 9px 25px rgba(27,69,112,.06);position:relative;overflow:hidden}.metric-line{position:absolute;height:4px;left:0;top:0;right:0}.metric-label{font-size:13px;color:var(--muted);font-weight:650}.metric-value{color:var(--deep);font-size:37px;font-weight:850;margin:7px 0}.metric-foot{color:#8494A5;font-size:11px;display:flex;gap:8px;align-items:center}.metric-foot span{padding:4px 9px;border-radius:99px;font-weight:800}
    .model-shell{background:#F5F9FD;border:1px solid #DFEAF4;border-radius:18px;padding:4px;box-shadow:inset 0 0 30px rgba(35,91,143,.04)}.model-tip{color:#71869B;font-size:12px;background:#F3F8FD;border:1px solid #E0EAF4;border-radius:9px;padding:9px 12px;margin-bottom:8px}.legend{display:flex;gap:15px;color:#60768B;font-size:12px;margin:5px 0 8px}.legend b{font-size:15px}.detail-card{background:#fff;border:1px solid #DFE9F3;border-radius:17px;padding:22px;box-shadow:0 10px 28px rgba(30,70,110,.07);min-height:525px}.detail-id{color:var(--blue);font-size:28px;font-weight:850}.detail-type{color:#73879A;font-size:13px;margin:3px 0 15px}.shi-ring{width:105px;height:105px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex-direction:column;margin:12px 0;background:#fff}.shi-ring b{font-size:30px;line-height:1}.shi-ring small{color:#8495A6;margin-top:4px}.detail-label{font-size:12px;color:#365775;font-weight:800;margin:15px 0 5px}.detail-text{font-size:13px;color:#667D92;line-height:1.75}.factor{background:#F4F8FC;border-radius:8px;padding:7px 10px;margin:6px 0;color:#536E86;font-size:12px}.ai-panel{background:linear-gradient(135deg,#102F52,#174D84);color:#fff;border-radius:20px;padding:27px 30px;box-shadow:0 14px 34px rgba(15,53,91,.16)}.ai-tag{color:#9CCBFF;font-size:10px;letter-spacing:.16em;font-weight:800}.ai-title{font-size:22px;font-weight:800;margin:7px 0 14px}.ai-body{color:#DCEBFA;font-size:14px;line-height:1.85}.ai-body strong{color:#fff}.ai-note{background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.12);border-radius:10px;padding:10px 13px;color:#BED8F3;font-size:12px;margin-top:16px}
    div[data-testid="stDataEditor"]{border:1px solid var(--line);border-radius:14px;padding:8px;box-shadow:0 8px 22px rgba(27,69,112,.05)}div[data-testid="stAlert"]{border-radius:12px}.stButton button{border-radius:9px;border-color:#D9E6F3;color:#244D72;font-weight:650}.stButton button:hover{border-color:var(--blue);color:var(--blue)}
    @media(max-width:760px){.hero{padding:25px 21px}.db-summary{grid-template-columns:1fr 1fr}.detail-card{min-height:auto}}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero">
      <div class="kicker">MULTI-LEVEL STRUCTURAL DIGITAL TWIN</div>
      <h1>建筑结构健康多层级集成评价系统</h1>
      <p>单构件状态感知 → 层级集成分析 → 整体结构风险评价</p>
      <div class="flow"><span>39 个结构构件</span><b>→</b><span>3 层空间孪生</span><b>→</b><span>关键构件控制</span><b>→</b><span>整体结构认知</span></div>
    </div>
    """,
    unsafe_allow_html=True,
)

base_frame = build_component_database()

section_header("01", "结构构件数据库", "三层教学楼模拟数据库 · 可修改 SHI 指数以进行情景推演")
st.markdown(
    """
    <div class="db-summary">
      <div class="mini-stat"><b>39</b><span>结构构件总数</span></div>
      <div class="mini-stat"><b>13 × 3</b><span>每层构件配置</span></div>
      <div class="mini-stat"><b>3</b><span>梁 / 柱 / 楼板类型</span></div>
      <div class="mini-stat"><b>16m × 12m</b><span>教学楼结构平面</span></div>
    </div>
    """,
    unsafe_allow_html=True,
)

editor_frame = base_frame[
    ["构件编号", "构件类型", "所在楼层", "空间位置", "SHI健康指数", "风险等级", "重要性权重", "主要影响因素"]
].copy()
editor_frame["主要影响因素"] = editor_frame["主要影响因素"].map("；".join)
edited = st.data_editor(
    editor_frame,
    hide_index=True,
    width="stretch",
    height=400,
    disabled=["构件编号", "构件类型", "所在楼层", "空间位置", "风险等级", "重要性权重", "主要影响因素"],
    column_config={
        "构件编号": st.column_config.TextColumn("构件编号", width="small"),
        "构件类型": st.column_config.TextColumn("构件类型", width="medium"),
        "所在楼层": st.column_config.TextColumn("楼层", width="small"),
        "空间位置": st.column_config.TextColumn("空间位置", width="large"),
        "SHI健康指数": st.column_config.NumberColumn("SHI（可编辑）", min_value=0, max_value=100, step=1, format="%.0f"),
        "风险等级": st.column_config.TextColumn("风险等级", width="small"),
        "重要性权重": st.column_config.NumberColumn("重要性权重", format="%.4f"),
        "主要影响因素": st.column_config.TextColumn("主要影响因素", width="large"),
    },
    key="tstru_component_editor_v2",
)
frame = apply_health_updates(base_frame, edited)

section_header("02", "多层级健康评价", "构件权重融合形成楼层评价，关键承载构件执行控制降级")
floor_indices = {floor: floor_health_index(frame, floor) for floor in FLOORS}
overall_index = float((frame["SHI健康指数"] * frame["重要性权重"]).sum())
overall_status, overall_note = controlled_overall_status(overall_index, frame)
metric_columns = st.columns(4)
metrics = [
    ("一层结构健康指数", floor_indices["一层"], health_level(floor_indices["一层"]), "楼层权重归一化"),
    ("二层结构健康指数", floor_indices["二层"], health_level(floor_indices["二层"]), "楼层权重归一化"),
    ("三层结构健康指数", floor_indices["三层"], health_level(floor_indices["三层"]), "楼层权重归一化"),
    ("整体建筑结构健康指数", overall_index, overall_status, overall_note),
]
for column, values in zip(metric_columns, metrics):
    column.markdown(metric_card(*values), unsafe_allow_html=True)

critical_risks = frame[
    frame["构件类型"].isin(["钢筋混凝土梁", "钢筋混凝土柱"])
    & (frame["SHI健康指数"] < 70)
]
if not critical_risks.empty:
    critical_ids = "、".join(critical_risks["构件编号"].tolist())
    st.error(f"关键构件控制：{critical_ids} 存在较高风险。即使加权均值处于安全区间，整体评价也降级为“{overall_status}”。")

section_header("03", "数字孪生模型", "整栋三层实体化建筑 · 楼层聚焦 · BIM 斜视浏览与构件点选")

if "tstru_floor" not in st.session_state:
    st.session_state.tstru_floor = "二层"
if "tstru_selected_component" not in st.session_state:
    st.session_state.tstru_selected_component = "B2-04"

selected_floor = st.segmented_control(
    "楼层选择",
    FLOORS,
    default=st.session_state.tstru_floor,
    selection_mode="single",
    key="tstru_floor_selector",
)
if selected_floor is None:
    selected_floor = st.session_state.tstru_floor
if selected_floor != st.session_state.tstru_floor:
    st.session_state.tstru_floor = selected_floor
    first_risk = frame[
        (frame["所在楼层"] == selected_floor) & (frame["风险等级"] == "风险")
    ]
    floor_subset = frame[frame["所在楼层"] == selected_floor]
    st.session_state.tstru_selected_component = (
        first_risk.iloc[0]["构件编号"] if not first_risk.empty else floor_subset.iloc[0]["构件编号"]
    )

if st.session_state.tstru_selected_component not in frame[
    frame["所在楼层"] == selected_floor
]["构件编号"].tolist():
    st.session_state.tstru_selected_component = frame[
        frame["所在楼层"] == selected_floor
    ].iloc[0]["构件编号"]

model_column, detail_column = st.columns([2.25, 0.95], gap="large")
with model_column:
    st.markdown(
        '<div class="model-tip">🖱️ 拖动旋转 · 滚轮缩放 · 单击实体或编号节点选择构件　｜　当前层彩色聚焦，其他楼层半透明保留　｜　蓝色为选中构件</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="legend"><span><b style="color:#25B47E">●</b> 安全</span><span><b style="color:#F2B134">●</b> 关注</span><span><b style="color:#E55353">●</b> 风险</span><span><b style="color:#1677FF">●</b> 当前选中</span></div>',
        unsafe_allow_html=True,
    )
    floor_figure = build_floor_model(
        frame, selected_floor, st.session_state.tstru_selected_component
    )
    chart_event = st.plotly_chart(
        floor_figure,
        width="stretch",
        theme=None,
        key=f"tstru_model_{selected_floor}",
        on_select="rerun",
        selection_mode="points",
        config={"displaylogo": False, "scrollZoom": True, "modeBarButtonsToRemove": ["toImage"]},
    )
    model_selected = extract_selected_component(chart_event)
    valid_ids = frame[frame["所在楼层"] == selected_floor]["构件编号"].tolist()
    if model_selected in valid_ids and model_selected != st.session_state.tstru_selected_component:
        st.session_state.tstru_selected_component = model_selected
        st.rerun()

    st.caption("模型点选辅助入口（模型设备兼容性备用）")
    quick_rows = frame[frame["所在楼层"] == selected_floor]
    quick_columns = st.columns(7)
    for index, (_, row) in enumerate(quick_rows.iterrows()):
        if quick_columns[index % 7].button(
            f"{health_icon(row['风险等级'])} {row['构件编号']}",
            key=f"tstru_quick_{selected_floor}_{row['构件编号']}",
            width="stretch",
        ):
            st.session_state.tstru_selected_component = row["构件编号"]
            st.rerun()

selected_row = frame[
    frame["构件编号"] == st.session_state.tstru_selected_component
].iloc[0]
selected_color = HEALTH_COLORS[selected_row["风险等级"]]
with detail_column:
    factor_html = "".join(
        f'<div class="factor">{html.escape(factor)}</div>'
        for factor in selected_row["主要影响因素"]
    )
    st.markdown(
        f"""
        <div class="detail-card">
          <div class="detail-id">{html.escape(selected_row['构件编号'])}</div>
          <div class="detail-type">{html.escape(selected_row['构件类型'])} · {html.escape(selected_row['所在楼层'])}</div>
          <div class="shi-ring" style="border:8px solid {selected_color}22;box-shadow:inset 0 0 0 2px {selected_color}"><b style="color:{selected_color}">{selected_row['SHI健康指数']:.0f}</b><small>SHI 指数</small></div>
          <span style="color:{selected_color};background:{selected_color}16;padding:5px 11px;border-radius:99px;font-size:12px;font-weight:800">{health_icon(selected_row['风险等级'])} {selected_row['风险等级']}</span>
          <div class="detail-label">空间位置</div><div class="detail-text">{html.escape(selected_row['空间位置'])}</div>
          <div class="detail-label">主要影响因素</div>{factor_html}
          <div class="detail-label">工程建议</div><div class="detail-text">{html.escape(selected_row['工程建议'])}</div>
          <div class="detail-label">重要性权重</div><div class="detail-text">{selected_row['重要性权重']:.4f}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

section_header("04", "AI 辅助结构诊断报告", "依据健康指数、承载角色、空间位置与权重生成辅助关注顺序")
analysis_frame = frame.copy()
analysis_frame["风险得分"] = analysis_frame.apply(
    lambda row: (100 - row["SHI健康指数"]) * (1 + row["重要性权重"] * 20)
    + (12 if row["构件类型"] in ["钢筋混凝土梁", "钢筋混凝土柱"] else 0),
    axis=1,
)
analysis_frame = analysis_frame.sort_values(["风险得分", "SHI健康指数"], ascending=[False, True])
priority = analysis_frame.head(5)
priority_html = "".join(
    f"<div><strong>{index}.</strong> {row['构件编号']}　{row['所在楼层']} · SHI {row['SHI健康指数']:.0f} · {row['风险等级']}</div>"
    for index, (_, row) in enumerate(priority.iterrows(), start=1)
)
risk_count = int((frame["风险等级"] == "风险").sum())
attention_count = int((frame["风险等级"] == "关注").sum())
st.markdown(
    f"""
    <div class="ai-panel">
      <div class="ai-tag">AI-ASSISTED STRUCTURAL DIAGNOSIS</div>
      <div class="ai-title">整体结构辅助诊断摘要</div>
      <div class="ai-body">
        <strong>当前整体状态</strong><br>39 个构件的加权健康指数为 <strong>{overall_index:.1f}</strong>；其中安全构件 {39-risk_count-attention_count} 个、关注构件 {attention_count} 个、风险构件 {risk_count} 个。建筑整体指标保持较高水平，但关键承载构件风险触发控制原则，最终评价为“<strong>{overall_status}</strong>”。<br><br>
        <strong>主要风险构件与建议关注顺序</strong><br>{priority_html}<br>
        <strong>风险原因分析</strong><br>二层 B2-04 梁与三层 C3-05 柱处于红色风险区间，局部刚度、裂缝和受力响应需优先复核。排序综合考虑 SHI 下降程度、梁柱承载角色以及构件权重，体现局部薄弱构件对整体安全认知的控制作用。
      </div>
      <div class="ai-note">⚠ 本结果用于 AI 辅助分析与巡检排序，不构成自动决策或结构安全鉴定；最终结论须由专业工程人员结合现场检测确认。</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    '<div style="text-align:center;color:#9AABBB;font-size:11px;margin-top:30px">建筑结构健康多层级集成评价系统 · 三层教学楼数字孪生竞赛原型 · 模拟数据</div>',
    unsafe_allow_html=True,
)
