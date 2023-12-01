import typing as _tp

import flet as _flt

import led_interface.gui.routes.monitor as _monitor
import led_interface.gui.routes.root as _root
from led_interface.gui.routes import ROUTE_TO_VIEWS
from led_interface.gui.routes.ROUTES import MONITOR_ROUTE, ROOT_ROUTE


def nav_rail(page: _flt.Page, select_idx: _tp.Optional[int] = 0) -> _flt.NavigationRail:
    expert_mode_indicator: _flt.Control = _flt.Text(
        "Expert\nMode" if page.expert_mode else "Normal\nMode"  # type: ignore
    )

    async def __expert_mode_state_change(e: _flt.ControlEvent):
        assert hasattr(e.page, "expert_mode")
        e.page.expert_mode = not e.page.expert_mode
        expert_mode_indicator.value = (
            "Expert\nMode" if e.page.expert_mode else "Normal\nMode"
        )
        await e.page.update_async()

    expert_mode_switch: _flt.Control = _flt.Switch(
        label_position=_flt.LabelPosition.RIGHT,
        value=page.expert_mode,  # type: ignore
    )
    expert_mode_switch.on_change = __expert_mode_state_change

    rail: _flt.NavigationRail = _flt.NavigationRail(
        selected_index=select_idx,
        label_type=_flt.NavigationRailLabelType.ALL,
        min_width=10,
        extended=False,
        min_extended_width=10,
        trailing=_flt.Column(controls=[expert_mode_switch, expert_mode_indicator]),
        destinations=[
            _flt.NavigationRailDestination(
                icon=_flt.icons.HOME,
                selected_icon=_flt.icons.HOME,
                label="",
            ),
            _flt.NavigationRailDestination(
                icon=_flt.icons.MONITOR,
                selected_icon=_flt.icons.MONITOR,
                label="",
            ),
        ],
    )

    async def __on_rail_change(e: _flt.ControlEvent):
        if e.control.selected_index == 0:
            await change_route(ROOT_ROUTE, e.page)
        elif e.control.selected_index == 1:
            await change_route(MONITOR_ROUTE, e.page)
        e.control.selected_index = None  # TODO: fix on flet version bump
        """
            Normally when using a NavigationRail the selected icon is changed and recolored.
            However, in version flet==0.14.0 there seems to be a bug where coloring is sticky and
            does not always correspond to the actually selected route.
        """
        return await e.control.update_async()

    rail.on_change = __on_rail_change
    return rail


async def change_route(new_route: str, page: _flt.Page) -> None:
    assert new_route in ROUTE_TO_VIEWS
    assert ROUTE_TO_VIEWS[new_route]
    page.views.remove(ROUTE_TO_VIEWS[new_route])
    page.views.append(ROUTE_TO_VIEWS[new_route])
    await page.go_async(new_route)
    # await page.views[-1].update_async()


def __prepend_navbar_in_view(view: _flt.View, rail: _flt.NavigationRail) -> None:
    assert view.controls and isinstance(view.controls[0], _flt.Row)
    if rail not in view.controls[0].controls:
        view.controls[0].controls.insert(0, rail)


async def register_routes(page: _flt.Page) -> None:
    rail = nav_rail(page, select_idx=None)

    root_view: _flt.View = _root.create_view(page)
    __prepend_navbar_in_view(root_view, rail)
    ROUTE_TO_VIEWS[ROOT_ROUTE] = root_view

    monitor_view: _flt.View = _monitor.create_view(page)
    __prepend_navbar_in_view(monitor_view, rail)
    ROUTE_TO_VIEWS[MONITOR_ROUTE] = monitor_view

    page.views.extend(ROUTE_TO_VIEWS.values())
    await change_route(ROOT_ROUTE, page)
