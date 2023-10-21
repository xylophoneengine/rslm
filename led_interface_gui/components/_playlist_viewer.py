from typing import List, Optional

import flet as flt

DEFAULT_GROUP_ID: str = "default_playlist_group"


class Playlist(flt.UserControl):
    def __init__(self, page: flt.Page, group: str = DEFAULT_GROUP_ID) -> None:
        super().__init__()
        self.page: flt.Page = page
        self.tracks: List[flt.Control] = []
        self.start_indicator: flt.Control = self.__create_seperator()
        self.group_id: str = group

    def __create_seperator(self) -> flt.Control:
        return flt.DragTarget(
            group=self.group_id,
            on_will_accept=self.drag_will_accept,
            on_accept=self.drag_accept,
            on_leave=self.on_drag_leave,
            content=flt.Container(
                bgcolor=flt.colors.WHITE,
                border_radius=flt.border_radius.all(30),
                height=10,
                opacity=0.0,
                expand=True,
            ),
        )

    def get_tracks(self) -> List[flt.Control]:
        return self.tracks

    def build(self) -> flt.Control:
        _contents: List[flt.Control] = []

        self.track_column: flt.Column = flt.Column(
            controls=[], spacing=0, scroll=flt.ScrollMode.ALWAYS
        )
        for _ in self.tracks:
            self.track_column.controls.append(_)
            self.track_column.controls.append(self.__create_seperator())

        _contents.append(self.start_indicator)
        _contents.append(self.track_column)

        _contents.append(
            flt.TextButton(
                text="Add Item",
                icon=flt.icons.ADD,
                on_click=self.add_item_handler,
            )
        )

        # _contents.append(self.item_name)

        self.view: flt.Control = flt.Container(
            content=flt.Column(
                spacing=0,
                tight=True,
                expand=True,
                controls=_contents,
            )
        )
        return self.view

    def add_item_handler(self, e: flt.ControlEvent) -> None:
        # self.page.views.clear()

        print("yeih")
        input: flt.Control = flt.TextField(
            label="enter text here",
        )

        def pop_view(e: flt.ControlEvent) -> None:
            print(input.value)
            self.add_item(input.value)
            self.page.views.pop()
            top_view = self.page.views[-1]
            self.page.go(route=top_view.route)

        # self.page.views.clear()
        self.page.views.append(
            flt.View(
                route="add_element",
                controls=[input, flt.TextButton(text="exit", on_click=pop_view)],
            )
        )
        top_view = self.page.views[-1]
        self.page.go(route=top_view.route)

        return

    def add_item(
        self,
        item: Optional[str] = None,
    ) -> None:
        if item:
            new_track: Track = Track(self.page, self, item)
            self.tracks.append(new_track)
            self.track_column.controls.append(new_track)
            self.track_column.controls.append(self.__create_seperator())
        self.view.update()
        self.page.update()

    def drag_accept(self, e: flt.DragTargetAcceptEvent) -> None:
        trg: flt.DragTarget = e.control
        assert trg
        if isinstance(trg.content, flt.Container):
            # remove element highlighting
            trg.content.opacity = 0.0

        _src: flt.Draggable = self.page.get_control(id=e.src_id)  # type: ignore
        assert _src
        if not _src.data:
            # Draggables containing a Track are expected to have the track stored in data
            self.update()
            return
        if not isinstance(_src.data, Track):
            # Draggables containing a Track are expected to have the track stored in data
            self.update()
            return
        src: Track = _src.data

        if src not in self.tracks:
            self.update()
            return

        if trg == self.start_indicator:
            # user wants to move target to the very start of the list
            src_idx: int = self.tracks.index(src)
            if src_idx == 0:
                self.update()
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
            self.update()
            return

        if trg not in self.track_column.controls:
            self.update()
            return

        src_idx: int = self.track_column.controls.index(src)
        trg_idx: int = self.track_column.controls.index(trg)

        if src_idx == 0 and trg_idx == 1:
            # move first element to first place
            self.update()
            return

        _len: int = len(self.track_column.controls)
        if src_idx == _len - 2 and trg_idx == _len - 1:
            # move last element to last place
            self.update()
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
        self.update()

    def drag_will_accept(self, e: flt.ControlEvent) -> None:
        drag_target: flt.DragTarget = e.control
        if isinstance(drag_target.content, flt.Container):
            drag_target.content.opacity = 1.0
            self.update()

    def on_drag_leave(self, e: flt.ControlEvent) -> None:
        drag_target: flt.DragTarget = e.control
        if isinstance(drag_target.content, flt.Container):
            drag_target.content.opacity = 0.0
            self.update()


class Track(flt.UserControl):
    def __init__(self, page: flt.Page, playlist: Playlist, label: str) -> None:
        super().__init__()
        self.playlist: Playlist = playlist
        self.data: str = label
        self.page: flt.Page = page
        self.view: flt.Control

    def __get_page(self) -> flt.Page:
        """
        flet sets the page attribute to None when using pop to remove Tracks from another control.
        This can be bad. to mitigate this problem, the page from the playlist can be used.
        """
        return self.page if self.page else self.playlist.page

    def build(self) -> flt.Control:
        short_name: str = (
            self.data if self.data and isinstance(self.data, str) else "add name here"
        )
        quickinfo_display: List[flt.Control] = [
            flt.Column(
                controls=[
                    flt.Icon(name=flt.icons.DRAG_HANDLE),
                ],
                # alignment=flt.MainAxisAlignment.START,
            ),
            flt.Column(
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
            flt.Column(
                controls=[
                    flt.IconButton(
                        icon=flt.icons.EDIT_ROUNDED, tooltip="Edit"
                    ),  # TODO implement
                ],
                # horizontal_alignment=flt.CrossAxisAlignment.END,
            ),
            flt.Column(
                controls=[
                    flt.IconButton(
                        icon=flt.icons.INFO_SHARP, tooltip="Edit"
                    ),  # TODO implement
                ],
                # horizontal_alignment=flt.CrossAxisAlignment.END,
            ),
        ]  # type: ignore due to linter bug. all elements are of type Control, but pylint does not recognize that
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

    def drag_accept(self, e: flt.DragTargetAcceptEvent) -> None:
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
        src_index: Optional[int] = self.playlist.get_tracks().index(src_track)
        trg_index: Optional[int] = self.playlist.get_tracks().index(trg_track)
        tracks: List[flt.Control] = self.playlist.get_tracks()
        tracks[src_index], tracks[trg_index] = tracks[trg_index], tracks[src_index]

        self.playlist.update()
        return

    def drag_leave(self, e: flt.ControlEvent) -> None:
        # print(f"drag leave: {type(e)}")
        return

    def drag_will_accept(self, e: flt.ControlEvent) -> None:
        # print(f"drag accept: {type(e)}")
        return

    def set_indicator_opacity(self, num) -> None:
        # self.playlist.set
        return
