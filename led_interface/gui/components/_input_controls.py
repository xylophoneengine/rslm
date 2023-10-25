import asyncio
import uuid
from typing import Any, List, Optional, Union

import flet as flt
from flet_core.control import OptionalNumber
from flet_core.ref import Ref
from flet_core.types import (
    AnimationValue,
    OffsetValue,
    ResponsiveNumber,
    RotateValue,
    ScaleValue,
)

import led_interface.gui._resize_handler as GlobalResizeHandler


class IntegerInput(flt.UserControl):
    def __init__(
        self,
        #
        # IntegerInput-specific
        #
        default_val: int,
        #
        # super()-specific
        #
        ref: Optional[Ref] = None,
        key: Optional[str] = None,
        left: OptionalNumber = None,
        top: OptionalNumber = None,
        right: OptionalNumber = None,
        bottom: OptionalNumber = None,
        height: OptionalNumber = None,
        width: OptionalNumber = None,
        expand: Union[None, bool, int] = None,
        col: Optional[ResponsiveNumber] = None,
        opacity: OptionalNumber = None,
        rotate: RotateValue = None,
        scale: ScaleValue = None,
        offset: OffsetValue = None,
        aspect_ratio: OptionalNumber = None,
        animate_opacity: AnimationValue = None,
        animate_size: AnimationValue = None,
        animate_position: AnimationValue = None,
        animate_rotation: AnimationValue = None,
        animate_scale: AnimationValue = None,
        animate_offset: AnimationValue = None,
        on_animation_end=None,
        tooltip: Optional[str] = None,
        visible: Optional[bool] = None,
        disabled: Optional[bool] = None,
        data: Any = None,
        #
        # IntegerInput-specific
        #
        int_range: Optional[List[int]] = None,
        valid_vals: Optional[List[int]] = None,
    ):
        super().__init__(
            ref=ref,
            key=key,
            width=width,
            height=height,
            left=left,
            top=top,
            right=right,
            bottom=bottom,
            expand=expand,
            col=col,
            opacity=opacity,
            rotate=rotate,
            scale=scale,
            offset=offset,
            aspect_ratio=aspect_ratio,
            animate_opacity=animate_opacity,
            animate_size=animate_size,
            animate_position=animate_position,
            animate_rotation=animate_rotation,
            animate_scale=animate_scale,
            animate_offset=animate_offset,
            on_animation_end=on_animation_end,
            visible=visible,
            disabled=disabled,
            data=data,
        )
        self.__async_lock = asyncio.Lock()
        self.tooltip: Optional[str] = tooltip
        self.uuid: uuid.UUID = uuid.uuid4()
        # print(width)
        # self.width: Union[float, int] = width
        if not self.width:
            self.width = 0
        # self.height: OptionalNumber = height

        if valid_vals is None and int_range is None:
            raise AssertionError(
                "Please pass a sequence of valid values or integer bounds."
            )
        if valid_vals and int_range:
            raise AssertionError(
                "Please pass a sequence of valid values or integer bounds. Not both"
            )

        self.default: int = default_val
        self.__range: Optional[List[int]] = int_range
        self.__valids: Optional[List[int]] = valid_vals
        self.value: Optional[int] = None

    def __int_slider(self) -> List[flt.Control]:
        assert self.__range
        assert len(self.__range) == 2
        assert self.width is not None

        self._slider: flt.Slider = flt.Slider(
            min=self.__range[0],
            max=self.__range[1],
            divisions=max(self.__range) - min(self.__range),
            value=int((max(self.__range) - min(self.__range)) * 0.5),
            width=self.width * 0.85,
            label="{value}",  # flet internally replaces {value} with slider value
        )
        self._field: flt.TextField = flt.TextField(
            value=str(int((max(self.__range) - min(self.__range)) * 0.5)),
            width=self.width * 0.15,
        )

        async def _slider_change(e: flt.ControlEvent, clear_val: bool = False) -> None:
            async with self.__async_lock:
                if not clear_val:
                    self._field.value = str(int(e.control.value))
                else:
                    self._field.value = None
                self.value = e.control.value
                await self._field.update_async()
                return await e.page.update_async()

        async def _field_change(e: flt.ControlEvent) -> None:
            async with self.__async_lock:
                try:
                    int(e.control.value)
                except ValueError:
                    return await _slider_change(e=e, clear_val=True)

                assert self.__range

                if int(e.control.value) > int(max(self.__range)):
                    e.control.value = str(int(max(self.__range)))
                    await self._field.update_async()
                elif int(e.control.value) < int(min(self.__range)):
                    e.control.value = str(int(min(self.__range)))
                    await self._field.update_async()

                self._slider.value = int(e.control.value)
                self.value = int(e.control.value)
            await self._slider.update_async()
            return await e.page.update_async()

        self._slider.on_change = _slider_change
        self._field.on_change = _field_change

        return [self._slider, self._field]

    def __int_dropdown(self) -> List[flt.Control]:
        assert self.__valids

        self.__dropdown: flt.Dropdown = flt.Dropdown(
            options=[flt.dropdown.Option(key=_) for _ in self.__valids],
            value=str(self.default),
        )

        async def __dropdown_change(e: flt.ControlEvent) -> None:
            self.value = e.control.value
            await e.page.update_async()

        self.__dropdown.on_change = __dropdown_change

        return [self.__dropdown]

    def build(self):
        self.view: flt.Control = flt.Container(content=flt.Text("TODO: Implement"))

        self.view = flt.Row(
            wrap=False,
            controls=self.__int_slider() if self.__range else self.__int_dropdown(),
            expand=True,
            spacing=0,
            alignment=flt.MainAxisAlignment.CENTER,
        )

        if self.tooltip:
            self.view = flt.Tooltip(message=self.tooltip, content=self.view)
        return self.view

    async def did_mount_async(self):
        async def __resize_int_slider(e: flt.ControlEvent) -> None:
            if self.width:
                self._slider.width = self.width * 0.845
                self._field.width = self.width * 0.145
            await self._slider.update_async()
            await self._field.update_async()

        async def __resize_int_dropdown(e: flt.ControlEvent) -> None:
            if self.width:
                self.__dropdown.width = self.width * 0.99
            await self.__dropdown.update_async()

        GlobalResizeHandler.add_resize_handler(
            event_id=self.uuid,
            handler=__resize_int_slider if self.__range else __resize_int_dropdown,
        )
        return await super().did_mount_async()

    async def will_unmount_async(self):
        GlobalResizeHandler.remove_resize_handler(event_id=self.uuid)
        return await super().will_unmount_async()
