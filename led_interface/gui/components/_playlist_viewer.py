# TODO document UserControls and Control interplay
import asyncio
import logging
import uuid
from types import ModuleType
from typing import Any, Dict, List, Optional, TypeVar, Union

import flet as flt

import led_interface.gui._resize_handler as GlobalResizeHandler
import led_interface.led_command_lib.common as _common_commands
import led_interface.led_command_lib.led as _led_commands
import led_interface.led_command_lib.power as _power_commands
import led_interface.led_command_lib.tec as _tec_commands
from led_interface.led_command_lib import GenericCommand
from led_interface.led_command_lib._generic_command import (
    API_CONFIG_PARAM_TYPE_BOOL_ID,
    API_CONFIG_PARAM_TYPE_FLOAT_ID,
    API_CONFIG_PARAM_TYPE_ID,
    API_CONFIG_PARAM_TYPE_INT_ID,
    API_CONFIG_PARAM_TYPE_STRING_ID,
    API_CONFIG_VALID_VALUES_SECTION_ID,
)

LOGGER = logging.getLogger("flet_core")
LOGGER.setLevel(logging.WARNING)

DEFAULT_GROUP_ID: str = "default_playlist_group"

COMMAND_LIBS: Dict[str, ModuleType] = {
    "COMMON": _common_commands,
    "LED": _led_commands,
    "POWER": _power_commands,
    "TEC": _tec_commands,
}

MACRO_SELECTOR_LABEL: str = "Custom Macro"
Track = TypeVar("Track")


class GenericCommandConfigurator(flt.UserControl):
    def __init__(
        self,
        page: flt.Page,
        cmd: Optional[GenericCommand] = None,
        visible: bool = False,
    ) -> None:
        super().__init__(visible=visible)
        self.__async_lock = asyncio.Lock()
        self.uuid: uuid.UUID = uuid.uuid4()
        self.cmd: Optional[GenericCommand] = cmd
        self.page: flt.Page = page
        self._col: flt.Column = flt.Column()
        self._col.controls.append(
            flt.Text("TODO: Implement GenericCommandConfigurator dialog")
        )

    async def is_valid(self) -> bool:
        async with self.__async_lock:
            try:
                assert self.cmd
                assert isinstance(self.cmd, GenericCommand)
                self.cmd.is_valid()
                return True
            except AssertionError:
                pass
            return False

    async def reset(self) -> None:
        async with self.__async_lock:
            try:
                assert self.cmd
                assert isinstance(self.cmd, GenericCommand)
            except AssertionError:
                return

            self._col.controls = []
            await self._col.update_async()
            await self.update_async()
            return await self.page.update_async()

    def __build_controls(self) -> List[flt.Control]:
        def __string_input_field(
            _attr: str, _attr_specs: Dict[str, Any]
        ) -> flt.Control:
            if API_CONFIG_VALID_VALUES_SECTION_ID in _attr_specs:
                # TODO: Dropdown menu with valid values
                return flt.Text(
                    f"TODO: string-Dropdown menu with valid values ({_attr})"
                )
            else:
                # TODO: TextInput field
                return flt.Text(f"TODO: TextInput field ({_attr})")

        def __int_input_field(_attr: str, _attr_specs: Dict[str, Any]) -> flt.Control:
            if API_CONFIG_VALID_VALUES_SECTION_ID in _attr_specs:
                # TODO: int-Dropdown menu with valid values
                return flt.Text(f"TODO: int-Dropdown menu with valid values ({_attr})")
            else:
                # TODO: TextInput field with integer casting")
                return flt.Text(f"TODO: TextInput field with integer casting ({_attr})")

        def __float_input_field(_attr: str, _attr_specs: Dict[str, Any]) -> flt.Control:
            if API_CONFIG_VALID_VALUES_SECTION_ID in _attr_specs:
                # TODO: float-Dropdown menu with valid values
                return flt.Text(
                    f"TODO: float-Dropdown menu with valid values ({_attr})"
                )
            else:
                # TODO: TextInput field with float casting")
                return flt.Text(f"TODO: TextInput field with float casting ({_attr})")

        def __bool_input_field(_attr: str, _attr_specs: Dict[str, Any]) -> flt.Control:
            # TODO: Switch for boolean values
            return flt.Text(f"TODO: Switch for boolean values ({_attr})")

        if not self.cmd:
            return []

        _return: List[flt.Control] = []
        for attr in self.cmd.sorted_param_list:
            attr_specs: Dict[str, Any] = self.cmd.get_attr_specs(attr=attr)

            if attr_specs[API_CONFIG_PARAM_TYPE_ID] == API_CONFIG_PARAM_TYPE_STRING_ID:
                _return.append(__string_input_field(_attr=attr, _attr_specs=attr_specs))
            elif attr_specs[API_CONFIG_PARAM_TYPE_ID] == API_CONFIG_PARAM_TYPE_INT_ID:
                _return.append(__int_input_field(_attr=attr, _attr_specs=attr_specs))
            elif attr_specs[API_CONFIG_PARAM_TYPE_ID] == API_CONFIG_PARAM_TYPE_FLOAT_ID:
                _return.append(__float_input_field(_attr=attr, _attr_specs=attr_specs))
            elif attr_specs[API_CONFIG_PARAM_TYPE_ID] == API_CONFIG_PARAM_TYPE_BOOL_ID:
                _return.append(__bool_input_field(_attr=attr, _attr_specs=attr_specs))
            else:
                raise ValueError(
                    f'unexpected attribute type: "{attr_specs[API_CONFIG_PARAM_TYPE_ID]}" for attribute "{attr}"'
                )
        return _return

    def build(self):
        # TODO implement
        self.view: flt.Container = flt.Container(content=self._col)
        return self.view

    async def toggle_visibility(self) -> bool:
        async with self.__async_lock:
            self.visible = not self.visible
        await self.update_async()
        return self.visible

    async def set_visibility(self, value: bool) -> bool:
        async with self.__async_lock:
            self.visible = value
        self._col.controls = self.__build_controls()
        await self._col.update_async()
        await self.update_async()
        await self.page.update_async()
        return self.visible


class CreateGenericCommandDialog(flt.UserControl):
    def __init__(self, page: flt.Page):
        super().__init__()
        self.__async_lock = asyncio.Lock()
        self.uuid: uuid.UUID = uuid.uuid4()
        self.page: flt.Page = page
        _options: List[flt.dropdown.Option] = [
            flt.dropdown.Option(_) for _ in COMMAND_LIBS
        ]
        _options.append(flt.dropdown.Option(MACRO_SELECTOR_LABEL))

        self.type_selector: flt.Dropdown = flt.Dropdown(
            label="Command Type",
            hint_text="Choose type of command to create",
            options=_options,
            autofocus=True,
            visible=True,
            # expand=True,
        )

        self.cmd_selector: flt.Dropdown = flt.Dropdown(
            label="Command",
            hint_text="Chose command to create.",
            autofocus=False,
            visible=False,
            # expand=True,
        )

        self.type_selector.on_change = self.__on_cmd_type_selection
        self.cmd_selector.on_change = self.__on_cmd_selection

        self.selector_row: flt.Row = flt.Row(
            controls=[
                self.type_selector,
                self.cmd_selector,
            ],
            wrap=True,
            expand=True,
            alignment=flt.MainAxisAlignment.CENTER,
        )

        self.cmd_configurator: GenericCommandConfigurator = GenericCommandConfigurator(
            page=page
        )

        self.dialogs: flt.Column = flt.Column(
            controls=[
                self.cmd_configurator,
            ]
        )

        self.output: Optional[GenericCommand] = None

    async def __on_cmd_type_selection(self, e: flt.ControlEvent) -> None:
        assert e.control
        assert isinstance(e.control, flt.Dropdown)

        if not e.control.value:
            return

        if (
            e.control.value not in COMMAND_LIBS
            and e.control.value != MACRO_SELECTOR_LABEL
        ):
            return

        if e.control.value == MACRO_SELECTOR_LABEL:

            async def close_banner(e: flt.ControlEvent) -> None:
                alert.open = False
                await self.page.update_async()

            alert: flt.AlertDialog = flt.AlertDialog(
                modal=True,
                content=flt.Text("Not Implemented. TODO: Implement"),
                actions=[flt.TextButton("Dismiss", on_click=close_banner)],
            )
            self.page.dialog = alert
            alert.open = True
            return await self.page.update_async()

        await self.cmd_configurator.reset()
        _options: List[flt.dropdown.Option] = []

        for _ in dir(COMMAND_LIBS[e.control.value]):
            if not _.startswith("_"):  # remove all non GenericCommand definitions
                cmd: Any = getattr(
                    COMMAND_LIBS[e.control.value],
                    _,
                )()
                assert isinstance(cmd, GenericCommand)
                _options.append(flt.dropdown.Option(_, text=cmd.base_command))

        self.cmd_selector.options = _options  # add new options
        self.cmd_selector.visible = True  # make field visible
        return await self.cmd_selector.focus_async()

    async def __on_cmd_selection(self, e: flt.ControlEvent) -> None:
        async with self.__async_lock:
            assert self.type_selector.value
            cmd: GenericCommand = getattr(
                COMMAND_LIBS[self.type_selector.value],
                e.control.value,
            )()
            self.output = cmd
            self.cmd_configurator.cmd = cmd
        await self.cmd_configurator.set_visibility(True)
        return

    def build(self):
        self.view = flt.Column(
            controls=[self.selector_row, self.dialogs],
            alignment=flt.MainAxisAlignment.CENTER,
        )
        return self.view

    async def reset(self, reset_focus: bool = True) -> None:
        async with self.__async_lock:
            self.output = None
            self.type_selector.value = None
            self.cmd_selector.value = None
            self.cmd_selector.visible = False

        await self.cmd_configurator.reset()

        if reset_focus:
            await self.cmd_configurator.set_visibility(False)
            await self.type_selector.focus_async()

        if self.page:
            await self.page.update_async()
        return

    async def did_mount_async(self) -> None:
        # called after component is added to the page
        async def resize(e: flt.ControlEvent) -> None:
            self.selector_row.width = self.dialogs.width = e.page.width * 0.85
            await self.selector_row.update_async()

        GlobalResizeHandler.add_resize_handler(event_id=self.uuid, handler=resize)
        await super().did_mount_async()

    async def will_unmount_async(self) -> None:
        # called before component is removed from page
        GlobalResizeHandler.remove_resize_handler(event_id=self.uuid)
        await super().will_unmount_async()


class Playlist(flt.UserControl):
    def __init__(self, page: flt.Page, group: str = DEFAULT_GROUP_ID) -> None:
        super().__init__()
        self.__async_lock = asyncio.Lock()
        self.uuid: uuid.UUID = uuid.uuid4()
        self.page: flt.Page = page
        self.tracks: List[flt.Control] = []
        self.group_id: str = group
        self.start_indicator: flt.Control = self.__create_seperator()
        self.cmd_creator: CreateGenericCommandDialog = CreateGenericCommandDialog(
            page=self.page
        )

    def __create_seperator(self) -> flt.Control:
        return flt.DragTarget(
            group=self.group_id,
            on_will_accept=self.drag_will_accept,
            on_accept=self.drag_accept,
            on_leave=self.on_drag_leave,
            content=flt.Container(
                bgcolor=flt.colors.WHITE,
                border_radius=flt.border_radius.all(value=20),
                height=20,
                opacity=0.0,
                expand=True,
            ),
        )

    async def get_tracks(self) -> List[flt.Control]:
        async with self.__async_lock:
            return self.tracks

    def build(self) -> flt.Control:
        _contents: List[flt.Control] = []

        self.track_column: flt.Column = flt.Column(
            controls=[],
            spacing=0,
            scroll=flt.ScrollMode.ALWAYS,
            alignment=flt.MainAxisAlignment.CENTER,
        )
        for _ in self.tracks:
            self.track_column.controls.append(_)
            self.track_column.controls.append(self.__create_seperator())

        _contents.append(self.start_indicator)
        _contents.append(self.track_column)

        # _contents.append(
        #     flt.TextButton(
        #         text="Add Item",
        #         icon=flt.icons.ADD,
        #         on_click=self.__open_add_track_dialog,
        #     )
        # )

        self.view: flt.Control = flt.Container(
            content=flt.Column(
                spacing=0,
                tight=True,
                expand=True,
                controls=_contents,
            ),
        )
        return self.view

    async def __add_track_dialog_close(self, e: flt.ControlEvent) -> None:
        self.page.splash = None
        GlobalResizeHandler.remove_resize_handler(event_id=self.uuid)
        await self.cmd_creator.reset(reset_focus=False)
        if self.page.floating_action_button:
            self.page.floating_action_button.visible = True
        await self.page.update_async()

    async def __add_track_dialog_apply(self, e: flt.ControlEvent) -> None:
        if self.cmd_creator.output:
            await self.add_item(item=self.cmd_creator.output)
            return await self.__add_track_dialog_close(e=e)

        async def close_alert(_e: flt.ControlEvent) -> None:
            _alert.open = False
            await _e.page.update_async()

        _alert: flt.AlertDialog = flt.AlertDialog(
            title=flt.Text("Please choose an item to add."),
            modal=False,
            open=True,
            actions_alignment=flt.MainAxisAlignment.END,
            actions=[
                flt.ElevatedButton(
                    text="Dismiss.",
                    color=flt.colors.WHITE,
                    bgcolor=flt.colors.RED,
                    icon=flt.icons.CANCEL_OUTLINED,
                    on_click=close_alert,
                )
            ],
        )

        e.page.dialog = _alert
        await e.page.update_async()
        return

    async def __open_add_track_dialog(self, e: flt.ControlEvent) -> None:
        async def resize(e: flt.ControlEvent) -> None:
            self.splash.height = 0.95 * e.page.height
            self.splash.width = 0.95 * e.page.width
            self.splash.padding = 0.02 * e.page.width
            await self.splash.update_async()

            self._dialog_section.height = 0.85 * e.page.height  # type: ignore
            self._dialog_section.width = 0.85 * e.page.width  # type: ignore
            await self._dialog_section.update_async()

            self._btn_section.height = 0.05 * e.page.height
            self._btn_section.width = 0.85 * e.page.width  # type: ignore
            await self._btn_section.update_async()

        GlobalResizeHandler.add_resize_handler(event_id=self.uuid, handler=resize)

        self._dialog_section: flt.Control = flt.Container(
            height=0.85 * self.page.height,
            width=0.85 * self.page.width,
            expand=True,
            alignment=flt.alignment.top_center,
            content=self.cmd_creator,
        )

        self._btn_section: flt.Container = flt.Container(
            height=0.05 * self.page.height,
            width=0.85 * self.page.width,
            alignment=flt.alignment.bottom_right,
            expand=True,
            content=flt.Row(
                controls=[
                    flt.FloatingActionButton(
                        text="Apply",
                        on_click=self.__add_track_dialog_apply,
                        icon=flt.icons.CHECK_OUTLINED,
                        bgcolor=flt.colors.GREEN,
                    ),
                    flt.FloatingActionButton(
                        text="Cancel",
                        on_click=self.__add_track_dialog_close,
                        icon=flt.icons.CANCEL_OUTLINED,
                        bgcolor=flt.colors.RED,
                    ),
                ],
                alignment=flt.MainAxisAlignment.END,
            ),
        )

        self.splash: flt.Container = flt.Container(
            width=0.95 * self.page.width,
            height=0.95 * self.page.height,
            padding=0.02 * self.page.width,
            bgcolor=flt.colors.BLACK,
            border_radius=flt.border_radius.all(30),
            content=flt.Column(
                controls=[self._dialog_section, self._btn_section], expand=True
            ),
            alignment=flt.alignment.center,
        )

        self.page.splash = flt.Container(
            expand=True, alignment=flt.alignment.center, content=self.splash
        )

        if self.page.floating_action_button:
            self.page.floating_action_button.visible = False
        return await self.page.update_async()

    async def add_item(
        self,
        item: Optional[GenericCommand] = None,
    ) -> None:
        if item:
            new_track: Track = Track(self.page, self, item)
            async with self.__async_lock:
                self.tracks.append(new_track)
                self.track_column.controls.append(new_track)
                self.track_column.controls.append(self.__create_seperator())
            await self.view.update_async()
            await self.page.update_async()

    async def remove_item(self, item: Track) -> None:
        async with self.__async_lock:
            if item not in self.tracks:
                return
            self.tracks.remove(item)
            track_idx: int = self.track_column.controls.index(item)
            self.track_column.controls.pop(track_idx)
            self.track_column.controls.pop(track_idx)
        await self.update_async()
        return

    async def drag_accept(self, e: flt.DragTargetAcceptEvent) -> None:
        trg: flt.DragTarget = e.control
        assert trg
        if isinstance(trg.content, flt.Container):
            # remove element highlighting
            trg.content.opacity = 0.0

        _src: flt.Draggable = self.page.get_control(id=e.src_id)  # type: ignore
        assert _src
        if not _src.data:
            # Draggables containing a Track are expected to have the track stored in data
            await self.update_async()
            return
        if not isinstance(_src.data, Track):
            # Draggables containing a Track are expected to have the track stored in data
            await self.update_async()
            return

        src: Track = _src.data

        if src not in self.tracks:
            await self.update_async()
            return

        if trg == self.start_indicator:
            # user wants to move target to the very start of the list
            src_idx: int = self.tracks.index(src)
            if src_idx == 0:
                await self.update_async()
                return

            self.tracks.pop(src_idx)
            self.tracks.insert(0, src)

            src_idx: int = self.track_column.controls.index(src)
            self.track_column.controls.pop(src_idx)  # pop Track
            seperator: flt.Control = self.track_column.controls.pop(
                src_idx
            )  # pop seperator
            self.track_column.controls.insert(0, seperator)
            self.track_column.controls.insert(0, src)

            print([x.data for x in self.tracks])
            await self.update_async()
            return

        if trg not in self.track_column.controls:
            await self.update_async()
            return

        src_idx: int = self.track_column.controls.index(src)
        trg_idx: int = self.track_column.controls.index(trg)

        if src_idx == 0 and trg_idx == 1:
            # move first element to first place
            await self.update_async()
            return

        _len: int = len(self.track_column.controls)
        if src_idx == _len - 2 and trg_idx == _len - 1:
            # move last element to last place
            await self.update_async()
            return

        prev_track: flt.Control = self.track_column.controls[trg_idx - 1]
        assert isinstance(prev_track, Track)
        # reorder visual representation
        self.track_column.controls.pop(src_idx)
        seperator: flt.Control = self.track_column.controls.pop(src_idx)
        trg_idx: int = self.track_column.controls.index(
            trg
        )  # trg_idx might have changed
        self.track_column.controls.insert(trg_idx + 1, seperator)
        self.track_column.controls.insert(trg_idx + 1, src)

        # reorder logical representation
        self.tracks.pop(self.tracks.index(src))
        self.tracks.insert(self.tracks.index(prev_track) + 1, src)

        print([x.data for x in self.tracks])
        await self.update_async()

    async def drag_will_accept(self, e: flt.ControlEvent) -> None:
        drag_target: flt.DragTarget = e.control
        if isinstance(drag_target.content, flt.Container):
            drag_target.content.opacity = 1.0
            await self.update_async()

    async def on_drag_leave(self, e: flt.ControlEvent) -> None:
        drag_target: flt.DragTarget = e.control
        if isinstance(drag_target.content, flt.Container):
            drag_target.content.opacity = 0.0
            await self.update_async()

    async def will_unmount_async(self) -> None:
        if self.page.floating_action_button:
            if self.page.floating_action_button.data == self.uuid:
                self.page.floating_action_button = None
        GlobalResizeHandler.remove_resize_handler(event_id=self.uuid)
        return await super().will_unmount_async()

    async def did_mount_async(self):
        self.page.floating_action_button = flt.FloatingActionButton(
            text="Add Item",
            icon=flt.icons.ADD,
            on_click=self.__open_add_track_dialog,
            data=self.uuid,
        )
        return await super().did_mount_async()


class Track(flt.UserControl):
    def __init__(
        self,
        page: flt.Page,
        playlist: Playlist,
        cmd: Union[List[GenericCommand], GenericCommand],
    ) -> None:
        super().__init__()
        assert cmd
        self.__async_lock = asyncio.Lock()
        self.playlist: Playlist = playlist
        self.data: Union[List[GenericCommand], GenericCommand] = cmd
        self.page: flt.Page = page
        self.view: flt.Control

    def __get_page(self) -> flt.Page:
        """
        flet sets the page attribute to None when using pop to remove Tracks from another control.
        This can be bad. to mitigate this problem, the page from the playlist can be used.
        """
        return self.page if self.page else self.playlist.page

    def build(self) -> flt.Control:
        if isinstance(self.data, GenericCommand):
            short_name: str = self.data.base_command
        elif isinstance(self.data, list):
            # TODO: implement macro labeling project
            short_name: str = "Custom Macro"
        else:
            raise AttributeError()

        quickinfo_display: List[flt.Control] = [
            flt.Column(  # drag handle
                controls=[
                    flt.Icon(name=flt.icons.DRAG_HANDLE),
                ],
                # alignment=flt.MainAxisAlignment.START,
            ),
            flt.Column(  # actual content
                controls=[
                    flt.Text(
                        value=f"Short Name here: {short_name}",
                        size=20,
                        weight=flt.FontWeight.BOLD,
                    ),
                    flt.Text(
                        value="other things here",
                        size=20,
                        weight=flt.FontWeight.BOLD,
                    ),
                ],
                expand=True,
            ),
            flt.Column(  # delete, info, edit buttons
                controls=[
                    flt.Row(
                        controls=[
                            flt.IconButton(
                                icon=flt.icons.DELETE_ROUNDED,
                                tooltip="Delete",
                                on_click=self.__delete,
                            ),  # TODO implement
                            flt.IconButton(
                                icon=flt.icons.INFO_ROUNDED, tooltip="Inspect"
                            ),  # TODO implement
                            flt.IconButton(
                                icon=flt.icons.EDIT_ROUNDED, tooltip="Edit"
                            ),  # TODO implement
                        ]
                    )
                ],
            ),
        ]
        card: flt.Card = flt.Card(
            elevation=1,
            data=self,
            content=flt.Container(
                padding=7,
                content=flt.Row(
                    alignment=flt.MainAxisAlignment.START,
                    controls=quickinfo_display,
                ),
            ),
        )
        self.view = flt.Draggable(
            group=self.playlist.group_id,
            content=flt.DragTarget(
                group=self.playlist.group_id,
                content=card,
                on_accept=self.drag_accept,
                on_leave=self.drag_leave,
                on_will_accept=self.drag_will_accept,
            ),
            data=self,
        )
        return self.view

    async def drag_accept(self, e: flt.DragTargetAcceptEvent) -> None:
        src: flt.Draggable = self.__get_page().get_control(id=e.src_id)  # type: ignore
        trg: flt.DragTarget = e.control.content

        assert src
        assert trg
        if not isinstance(src.data, Track):
            return
        if not isinstance(trg.data, Track):
            return

        src_track: Track = src.data
        trg_track: Track = trg.data

        if src_track == trg_track:
            return

        if src_track.playlist != self.playlist:  # guard against multiple pplaylists
            return

        # swap visual representation
        tracks: List[flt.Control] = self.playlist.track_column.controls
        src_index: Optional[int] = self.playlist.track_column.controls.index(src_track)
        trg_index: Optional[int] = self.playlist.track_column.controls.index(trg_track)
        tracks[src_index], tracks[trg_index] = tracks[trg_index], tracks[src_index]

        # swap data representation
        tracks: List[flt.Control] = await self.playlist.get_tracks()
        src_index: Optional[int] = tracks.index(src_track)
        trg_index: Optional[int] = tracks.index(trg_track)

        tracks[src_index], tracks[trg_index] = tracks[trg_index], tracks[src_index]

        await self.playlist.update_async()
        return

    async def __delete(self, e: flt.ControlEvent) -> None:
        async def __abort(e: flt.ControlEvent) -> None:
            _alert.open = False
            await e.page.update_async()

        async def __accept(e: flt.ControlEvent) -> None:
            await self.playlist.remove_item(self)
            await self.__get_page().update_async()
            await __abort(e)

        _alert: flt.AlertDialog = flt.AlertDialog(
            title=flt.Text("Are you sure you want to delete this element?"),
            actions_alignment=flt.MainAxisAlignment.END,
            actions=[
                flt.ElevatedButton(
                    text="Yes.",
                    on_click=__accept,
                    bgcolor=flt.colors.GREEN,
                    icon=flt.icons.CHECK_OUTLINED,
                    color=flt.colors.WHITE,
                ),
                flt.ElevatedButton(
                    text="No.",
                    on_click=__abort,
                    bgcolor=flt.colors.RED,
                    icon=flt.icons.CANCEL_OUTLINED,
                    color=flt.colors.WHITE,
                ),
            ],
        )

        self.__get_page().dialog = _alert
        _alert.open = True
        await self.__get_page().update_async()

    async def drag_leave(self, e: flt.ControlEvent) -> None:
        # print(f"drag leave: {type(e)}")
        return

    async def drag_will_accept(self, e: flt.ControlEvent) -> None:
        # print(f"drag accept: {type(e)}")
        return

    async def set_indicator_opacity(self, num) -> None:
        # self.playlist.set
        return
