import asyncio as _asyncio
import uuid as _uuid

import flet as _flt

from led_interface.gui.backend import LED_BACKEND
from led_interface.gui.components._playlist_viewer import Playlist as _Playlist

# TODO: implement control


class PlayerControls(_flt.UserControl):
    def __init__(self, playlist: _Playlist):
        """
        make sure that the passed playlist is empty as it will get populated using the LED_BACKEND
        """
        super().__init__()
        assert playlist and not playlist.tracks
        self._async_lock = _asyncio.Lock()
        self.is_mounted: _asyncio.Event = _asyncio.Event()
        self.uuid: _uuid.UUID = _uuid.uuid4()
        self.playlist: _Playlist = playlist

    def build(self):
        assert LED_BACKEND is not None

        self.play_button = _flt.IconButton(
            icon=_flt.icons.PLAY_ARROW, on_click=self.on_play_click, tooltip="Play"
        )
        self.pause_button = _flt.IconButton(
            icon=_flt.icons.PAUSE, on_click=self.on_pause_click, tooltip="Pause"
        )
        self.stop_button = _flt.IconButton(
            icon=_flt.icons.STOP, on_click=self.on_stop_click, tooltip="Stop"
        )
        self.next_button = _flt.IconButton(
            icon=_flt.icons.SKIP_NEXT, on_click=self.on_next_click, tooltip="Next"
        )
        self.previous_button = _flt.IconButton(
            icon=_flt.icons.SKIP_PREVIOUS,
            on_click=self.on_previous_click,
            tooltip="Previous",
        )
        self.buttons = _flt.Row(
            controls=[
                self.previous_button,
                self.play_button,
                self.pause_button,
                self.stop_button,
                self.next_button,
            ],
            alignment=_flt.MainAxisAlignment.CENTER,
            expand=True,
        )

        self.view = _flt.Container(
            self.buttons,
        )

        self.last_idx: int = -1

        return self.view

    async def highlight_butons(self):
        assert LED_BACKEND
        for btn in [
            self.previous_button,
            self.play_button,
            self.pause_button,
            self.stop_button,
            self.next_button,
        ]:
            btn.selected = False

        if LED_BACKEND.is_playing():
            self.play_button.selected = True
        elif LED_BACKEND.is_paused():
            self.pause_button.selected = True
        else:
            self.stop_button.selected = True

        for btn in [
            self.previous_button,
            self.play_button,
            self.pause_button,
            self.stop_button,
            self.next_button,
        ]:
            await btn.update_async()

    async def did_mount_async(self) -> None:
        self.is_mounted.set()
        await super().did_mount_async()

        async def __load_tracks():
            assert LED_BACKEND
            for i in range(0, 10):
                if not self.is_mounted.is_set():
                    return
                if self.page:
                    # TODO: implement logging
                    playlist = await LED_BACKEND.get_playlist(
                        session_id=self.page.session_id
                    )
                    await self.playlist.add_cmds(playlist)
                    await self.highlight_butons()
                    await self.playlist.update_async()
                    if playlist:
                        await self.playlist.highlight_track(idx=0)
                    await self.playlist.update_async()
                    return
                await _asyncio.sleep(delay=0.5)

        _asyncio.create_task(__load_tracks())
        _asyncio.create_task(self.__highlight_current_track())

    async def will_unmount_async(self) -> None:
        self.is_mounted.clear()
        return await super().will_unmount_async()

    async def __highlight_current_track(self) -> None:
        assert LED_BACKEND
        while self.is_mounted.is_set():
            if not LED_BACKEND.is_playing() or not self.page:
                await _asyncio.sleep(delay=1.5)
                continue
            idx: int = await LED_BACKEND.next_track_idx()
            # if self.last_idx == idx:
            #     return
            # self.last_idx = idx
            await self.playlist.highlight_track(idx=idx)
            await self.playlist.update_async()
            await _asyncio.sleep(delay=1.5)

    async def on_play_click(self, e: _flt.ControlEvent) -> None:
        assert LED_BACKEND
        assert self.page
        await LED_BACKEND.play(self.page.session_id)
        await self.highlight_butons()

    async def on_pause_click(self, e: _flt.ControlEvent) -> None:
        assert LED_BACKEND
        assert self.page
        await LED_BACKEND.pause(self.page.session_id)
        await self.highlight_butons()

    async def on_stop_click(self, e: _flt.ControlEvent) -> None:
        assert LED_BACKEND
        assert self.page
        await LED_BACKEND.stop(self.page.session_id)
        await self.highlight_butons()

    async def on_next_click(self, e: _flt.ControlEvent) -> None:
        assert LED_BACKEND
        assert self.page
        await LED_BACKEND.next(self.page.session_id)

    async def on_previous_click(self, e: _flt.ControlEvent) -> None:
        assert LED_BACKEND
        assert self.page
        await LED_BACKEND.previous(self.page.session_id)

    async def rebuild(self):
        if LED_BACKEND:
            await self.playlist.reset()
            await self.playlist.add_cmds(
                await LED_BACKEND.get_playlist(session_id=self.page.session_id)
            )
            await self.playlist.update_async()
            await self.playlist.highlight_track(idx=await LED_BACKEND.next_track_idx())
            await self.playlist.update_async()
