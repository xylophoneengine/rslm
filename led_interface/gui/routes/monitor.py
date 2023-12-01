import flet as _flt

from led_interface.gui.routes.ROUTES import MONITOR_ROUTE

ROUTE: str = MONITOR_ROUTE


def create_view(page: _flt.Page) -> _flt.View:
    view: _flt.View = _flt.View(
        route=ROUTE,
        controls=[
            _flt.Row(
                expand=True,
                controls=[_flt.Text("TODO: Implement Monitoring")],
            )
        ],
    )
    return view
