import asyncio as _asyncio
import logging
import typing as _tp
from queue import Queue

from rslm._executor import CmdExecutor, CommandPlayer, execute_cmd
from rslm._hw_interface import GenericHardwareSimulator, hw_response_simulator
from rslm.led_command_lib import ConsecutiveCommands, GenericCommand
from rslm.led_command_lib.tec import TecStatus
from rslm.macros import InitLeds

logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)

MONITORING_CMD: GenericCommand.__class__ = TecStatus


class LedBackend:
    def __init__(
        self,
        config_file: str = "./hw_config.toml",  # fqdn of the LED hardware config
        simulate_hardware: bool = True,
    ) -> None:
        # configure_generic_commands(config_file=config_file)
        self.__simulation_mode: bool = simulate_hardware
        self.cmd_executor: CmdExecutor = CmdExecutor(
            hw_interface=GenericHardwareSimulator() if simulate_hardware else None,
            hw_response_callable=hw_response_simulator if simulate_hardware else None,
            config_file=config_file,
        )
        self.async_lock: _asyncio.Lock = _asyncio.Lock()
        self.session_id: _tp.Optional[str] = None
        self.cmd_player: CommandPlayer = CommandPlayer(
            cmds=[], executor=self.cmd_executor
        )

        self.__monitor_result: _tp.Optional[GenericCommand] = None

    def get_monitoring_result(self) -> _tp.Optional[_tp.Dict[str, _tp.Any]]:
        if not self.__monitor_result:
            return {}
        return self.__monitor_result.get_cmd_result_as_dict()

    async def _monitoring_loop(self, cmd_executor: CmdExecutor) -> None:
        while True:
            await _asyncio.sleep(1.5)

    async def aquire(self, session_id: str) -> bool:
        if session_id == self.session_id:
            return True
        if not self.async_lock.locked():
            self.session_id = session_id
            await self.async_lock.acquire()
            LOGGER.info("session: %s aquired lock", session_id)
            return True
        return False

    async def release(self, session_id: str) -> bool:
        if session_id != self.session_id:
            return False

        LOGGER.info("session: %s releasing lock", session_id)

        self.session_id = None
        if not self.async_lock.locked():
            return True
        self.async_lock.release()
        return True

    async def _force_release(self) -> None:
        self.session_id = None
        if not self.async_lock.locked():
            return
        self.async_lock.release()

    async def play(self, session_id: str) -> None:
        if not self.session_id == session_id:
            return
        if self.cmd_player.is_paused():
            self.cmd_player.pause()
            return
        self.cmd_player.play()

    async def pause(self, session_id: str) -> None:
        if self.session_id == session_id:
            self.cmd_player.pause()

    async def stop(self, session_id: str) -> None:
        if not self.session_id == session_id:
            return
        self.cmd_player.stop()
        execute_cmd(cmd=InitLeds(preconstruct=True), executor=self.cmd_executor)
        self.cmd_executor.input_queue = Queue()

    async def next(self, session_id: str) -> None:
        if self.session_id == session_id:
            self.cmd_player.next()

    async def toggle_repeat(self, session_id: str) -> None:
        if self.session_id == session_id:
            self.cmd_player.toggle_repeat()

    async def previous(self, session_id: str) -> None:
        if self.session_id == session_id:
            self.cmd_player.previous()

    async def get_playlist(
        self, session_id: str
    ) -> _tp.Sequence[_tp.Union[GenericCommand, ConsecutiveCommands]]:
        if session_id == self.session_id:
            return self.cmd_player.get_playlist()
        return []

    async def set_playlist(
        self,
        session_id: str,
        playlist: _tp.Sequence[_tp.Union[GenericCommand, ConsecutiveCommands]],
    ) -> bool:
        if session_id != self.session_id:
            return False
        self.cmd_player.set_playlist(playlist)
        return True

    async def reset(self, session_id: str) -> None:
        await self.stop(session_id=session_id)

    async def execute_cmd(self, session_id: str, cmd: GenericCommand) -> bool:
        if self.session_id != session_id:
            return False
        execute_cmd(cmd=cmd, executor=self.cmd_executor)
        return True

    def _execute_cmd(self, cmd: _tp.Union[GenericCommand, ConsecutiveCommands]):
        """
        Regular users please do not use this!! It is used internally on startup
        """
        execute_cmd(cmd=cmd, executor=self.cmd_executor)

    def _set_playlist(
        self,
        playlist: _tp.Sequence[_tp.Union[GenericCommand, ConsecutiveCommands]],
    ) -> None:
        self.cmd_player.set_playlist(playlist)

    async def next_track_idx(self) -> int:
        return self.cmd_player.next_command_idx()

    def is_playing(self) -> bool:
        return self.cmd_player.is_playing()

    def is_paused(self) -> bool:
        return self.cmd_player.is_paused()

    def is_repeating(self) -> bool:
        return self.cmd_player.is_repeating()

    def get_progressed_time(self) -> float:
        return self.cmd_player.get_progressed_time()

    def get_cmd_delay(self) -> float:
        return self.cmd_player.get_current_track_duration()

    def is_simulating(self) -> bool:
        return self.__simulation_mode
