"""Plotly figures for the dashboard."""
from __future__ import annotations

from i18n import t  # noqa: E402

import numpy as np
import plotly.graph_objects as go


def image_figure(rgb, project=None, show_area=True, show_points=True, show_ticks=True, height=620, grid=None):
    h, w = rgb.shape[:2]
    fig = go.Figure(go.Image(z=rgb))
    if project is not None:
        a = project.plot_area
        if show_area and a:
            fig.add_shape(type="rect", x0=a["x0"], y0=a["y0"], x1=a["x1"], y1=a["y1"], line=dict(color="#12B76A", width=2, dash="dash"))
            if a.get("x_axis_y") is not None:
                fig.add_shape(type="line", x0=0, x1=w, y0=a["x_axis_y"], y1=a["x_axis_y"], line=dict(color="#F04438", width=1))
            if a.get("y_axis_x") is not None:
                fig.add_shape(type="line", y0=0, y1=h, x0=a["y_axis_x"], x1=a["y_axis_x"], line=dict(color="#F04438", width=1))
        if show_ticks and project.ticks.get("pixels"):
            tk = project.ticks["pixels"]
            if a and a.get("x_axis_y") is not None:
                fig.add_trace(go.Scatter(x=tk.get("x", []), y=[a["x_axis_y"] + 6] * len(tk.get("x", [])), mode="markers+text",
                                         text=[f"X{i + 1}" for i in range(len(tk.get("x", [])))], textposition="bottom center",
                                         marker=dict(symbol="triangle-up", color="#F79009", size=9), name="x ticks"))
            if a and a.get("y_axis_x") is not None:
                fig.add_trace(go.Scatter(x=[a["y_axis_x"] - 6] * len(tk.get("y", [])), y=tk.get("y", []), mode="markers+text",
                                         text=[f"Y{i + 1}" for i in range(len(tk.get("y", [])))], textposition="middle left",
                                         marker=dict(symbol="triangle-right", color="#F79009", size=9), name="y ticks"))
        if grid:
            for yy in grid.get("h", []):
                fig.add_shape(type="line", x0=a["x0"], x1=a["x1"], y0=yy, y1=yy, line=dict(color="#7A5AF8", width=1, dash="dot"))
        if show_points:
            for s in project.series:
                pts = [p for p in s.points if p.px is not None]
                fig.add_trace(go.Scatter(x=[p.px for p in pts], y=[p.py for p in pts], mode="markers", name=s.name,
                                         marker=dict(size=5, color=s.color, line=dict(color="black", width=1)),
                                         customdata=[[p.index, p.x, p.y, p.status, p.confidence] for p in pts],
                                         hovertemplate="#%{customdata[0]}<br>x=%{customdata[1]:.5g}<br>y=%{customdata[2]:.5g}"
                                                       "<br>%{customdata[3]} (%{customdata[4]:.2f})<extra>" + s.name + "</extra>"))
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), dragmode="pan",
                      xaxis=dict(showgrid=False, range=[0, w]), yaxis=dict(showgrid=False, range=[h, 0], scaleanchor="x"),
                      legend=dict(orientation="h", y=-0.05))
    return fig


def data_figure(project, mode="lines", fits: dict | None = None, height=520, title=None, style=None):
    style = style or {}
    fig = go.Figure()
    for s in project.series:
        if not s.visible:
            continue
        pts = sorted([p for p in s.points if p.x is not None], key=lambda p: p.x)
        col = style.get("colors", {}).get(s.id, s.color)
        fig.add_trace(go.Scatter(x=[p.x for p in pts], y=[p.y for p in pts], mode=mode, name=s.name,
                                 line=dict(color=col, width=style.get("lw", 2)), marker=dict(size=5, color=col),
                                 error_y=dict(type="data", symmetric=False, array=[p.y_err_plus or 0 for p in pts],
                                              arrayminus=[p.y_err_minus or 0 for p in pts], visible=any(p.y_err_plus for p in pts))))
    for name, (x, y, col) in (fits or {}).items():
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name=name, line=dict(color=col, dash="dash", width=1.5)))
    c = project.chart
    xl = (c.x_label or t('X (نامشخص)')) + (f" ({c.x_unit})" if c.x_unit else "")
    yl = (c.y_label or "Y") + (f" ({c.y_unit})" if c.y_unit else "")
    fig.update_layout(height=height, title=title or style.get("title") or c.title or None, xaxis_title=style.get("xlabel", xl),
                      yaxis_title=style.get("ylabel", yl), template=style.get("template") or None,
                      legend=dict(orientation="h", y=-0.18), margin=dict(l=10, r=10, t=40, b=10))
    if project.calib_x.scale != "linear":
        fig.update_xaxes(type="log")
    if project.calib_y.scale != "linear":
        fig.update_yaxes(type="log")
    if style.get("xlim"):
        fig.update_xaxes(range=style["xlim"])
    if style.get("ylim"):
        fig.update_yaxes(range=style["ylim"])
    return fig


def simple_line(x, y, name, color="#2E6BE6", height=300, xlabel="x", ylabel="y"):
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", name=name, line=dict(color=color)))
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10), xaxis_title=xlabel, yaxis_title=ylabel, template=None)
    return fig


def bar(names, values, colors, title, height=320):
    fig = go.Figure(go.Bar(x=names, y=values, marker_color=colors))
    fig.update_layout(height=height, title=title, margin=dict(l=10, r=10, t=40, b=10), template=None)
    return fig


def heat(mat, labels, title):
    fig = go.Figure(go.Heatmap(z=np.asarray(mat), x=labels, y=labels, colorscale="RdBu", zmin=-1, zmax=1, text=np.round(mat, 3),
                               texttemplate="%{text}"))
    fig.update_layout(height=380, title=title, margin=dict(l=10, r=10, t=40, b=10))
    return fig
