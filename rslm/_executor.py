import logging
import threading
from queue import Empty, Queue
from time import perf_counter, sleep
from typing import Callable, List, Optional, Sequence, Union

import tomllib_python311
from rslm.__sigint_handling import SIGINT_RECEIVED
from rslm._hw_interface import BaseHardwareSimulatorClass, HWInterface, execute_command
from rslm.led_command_lib import (
    ConsecutiveCommands,
    GenericCommand,
    cmd_carbon_copy,
    configure_generic_commands,
)

# from rslm.led_command_lib._command_builder import CommandBuilder

logging.getLogger(__name__).addHandler(logging.NullHandler())
LOGGER = logging.getLogger(__name__)
LOGGER_DEBUG_ENABLED: bool = LOGGER.isEnabledFor(logging.DEBUG)
LOGGER_INFO_ENABLED: bool = LOGGER.isEnabledFor(logging.INFO)


HARDWARE_CONFIG_SECTION: str = "HARDWARE_INFO"
"""this constant is the section name in which the hardware configuration is stored
take a look at the default toml file for more information
"""


class CmdExecutor:
    """The ```CmdExecutor``` handles the execution of ```GenericCommands``` on the LED hardware.
    Basically it is a thread with an input queue and awaits elements to execute.
    To adapt this class to other hardware setups exchange the interfacing
    class and execution callable.
    """

    def __init__(
        self,
        hw_interface: Optional[BaseHardwareSimulatorClass] = None,
        hw_response_callable: Optional[Callable] = None,
        daemon_mode: bool = False,
        config_file: str = "./hw_config.toml",
    ):
        """CmdExecutor constructor
        # Parmaters:
        hw_interface:
            class which interfaces with the LED hardware. If None, ```HWInterface``` is used.

        hw_response_callable:
            a callable that takes a ```BaseHardwareSimulatorClass```, commands,
            and, an integer as input to execute passed ```GenericCommand```s.

        daemon_mode:
            a boolean flag. If ```True``` threads are started as deamon.

        config_file:
            path to the hardware configuration toml file as string
        """
        configure_generic_commands(config_file=config_file)

        self.hw: BaseHardwareSimulatorClass = (
            hw_interface
            if hw_interface
            else HWInterface(
                tomllib_python311.load(open(config_file, "rb"))[  # type: ignore
                    HARDWARE_CONFIG_SECTION
                ]
            )
        )
        """the LED hardware low-level-ish interfacing class.
        Take a look at ```HWInterface``` for the default implementation
        """

        self.__hw_response_callable: Callable = (
            hw_response_callable if hw_response_callable else execute_command
        )
        """interfacing function used to execute ```GenericCommand```s."""

        self.input_queue: Queue[Union[GenericCommand, List[GenericCommand]]] = Queue()
        """the Queue where commands to be executed are placed into"""

        # self.output_queue: Queue[GenericCommand] = Queue()
        self.__thread: Optional[threading.Thread] = None
        """the thread which handles execution of elements in the Queue"""

        self.__running: bool = False
        """boolean flag indicating if the ```CmdExecutor``` is considered running"""

        self.__processing_done: threading.Event = threading.Event()
        """used internally by the execution thread to indicate
        if endless processing loop has been exited"""

        self.__is_deamon: bool = daemon_mode
        """boolean flag indicating if threads shall be started in daemon mode"""

    def __process_generic_command(self, cmd: GenericCommand) -> None:
        """command handling the execution of a single ```GenericCommand```.
        # Parameters:
        cmd:
            the ```GenericCommand```to execute

        # Raises:
            * forwards all raised exceptions to caller.
        """
        if LOGGER_INFO_ENABLED:
            LOGGER.info("Now processing command %s: '%s'", cmd.uuid, str(cmd))
        try:
            self.__hw_response_callable(self.hw, cmd)
        except KeyboardInterrupt as _k:
            raise _k
        except Exception as e:
            raise e

    def __generic_command_processing_loop(self) -> None:
        """this method implements the command execution loop which is run in a seperate thread"""

        def __execute_single_command(_cmd: GenericCommand):
            if _cmd.timed_out.is_set():  # TODO implement timeout behaviour
                return
            if SIGINT_RECEIVED.is_set():
                LOGGER.critical("Received SIGINT. Now terminating.")
                return
            try:
                self.__process_generic_command(_cmd)
                with _cmd.lock:
                    _cmd.lock.notify()
            except KeyboardInterrupt as _k:
                raise _k

        def __execute_multiple_commands(_cmds: List[GenericCommand]):
            for _cmd in _cmds:
                if SIGINT_RECEIVED.is_set():
                    LOGGER.critical("Received SIGINT. Now terminating.")
                    return
                if isinstance(_cmd, GenericCommand):
                    __execute_single_command(_cmd)
                elif isinstance(_cmd, list):
                    __execute_multiple_commands(_cmd)
                else:
                    raise TypeError(
                        "Only GenericCommands and List[GenericCommand] are supported."
                    )

        while self.__running:
            # if not self.input_queue.empty():
            try:
                cmd: Union[GenericCommand, List[GenericCommand]] = self.input_queue.get(
                    block=True, timeout=1
                )
                # TODO implement proper timeout behaviour
                if isinstance(cmd, GenericCommand):
                    __execute_single_command(cmd)
                elif isinstance(cmd, list):
                    __execute_multiple_commands(cmd)
                else:
                    raise TypeError(
                        "Only GenericCommands and List[GenericCommand] are supported."
                    )
            except Empty:
                pass
            except KeyboardInterrupt as _k:
                LOGGER.error("Encountered KeyboardInterrupt. Now shutting down.")
                self.__running = False
                self.__processing_done.set()
                self.stop_processing_thread()
                raise _k
            except Exception as _e:
                LOGGER.exception("Encountered unexpected Exception. Now shutting down.")
                self.__running = False
                self.__processing_done.set()
                self.stop_processing_thread()
                raise _e
        self.__processing_done.set()

    def start_processing_thread(self) -> None:
        """this method starts the thread which handles the execution of ```GenericCommand```s."""
        try:
            self.__running = True
            self.__processing_done.clear()
            self.__thread = threading.Thread(
                target=self.__generic_command_processing_loop
            )
            self.__thread.setDaemon(self.__is_deamon)
            self.__thread.start()
        except KeyboardInterrupt as _k:
            LOGGER.error("Encountered KeyboardInterrupt. Now shutting down.")
            raise _k
        except Exception as _e:
            LOGGER.exception("Encountered unexpected Exception. Now shutting down.")
            self.stop_processing_thread()
            raise _e

    def stop_processing_thread(self) -> None:
        """stops the execution thread by waiting for the current execution to complete,
        flushing all Queue content and joining the thread.
        """
        try:
            if LOGGER_DEBUG_ENABLED:
                LOGGER.debug("Killing CommandExecutor in 2 seconds")
            sleep(2)
            self.hw.close_port()
            if self.__is_deamon or self.__running is False:
                return
            if LOGGER_DEBUG_ENABLED:
                LOGGER.debug("Now killing CommandExecutor")

            self.__running = False
            # wait for last cmd to finish processing
            self.__processing_done.wait()
            if self.__thread:
                self.__thread.join()
                self.__thread = None
            # flush input queue
            self.input_queue = Queue()
        except KeyboardInterrupt as _k:
            LOGGER.critical("Encountered KeyboardInterrupt during shutdown.")
            LOGGER.critical("Proceeding to shutdown safely.")
            self.__running = False
            self.__processing_done.set()
            if self.__thread:
                self.__thread.join()
                self.__thread = None
            self.input_queue = Queue()
            raise _k
        except Exception as _e:
            LOGGER.exception("Encountered unexpected Exception.")
            raise _e

    def is_running(self) -> bool:
        """returns True if the ```CmdExecutor``` is running."""
        return True if self.__running else False


def execute_command_w_logging(
    processor: CmdExecutor, cmd: Union[GenericCommand, List[GenericCommand]]
) -> None:
    """helper method which simplifies the execution
    of ```GenericCommand```s using a ```CommandExecutor```.
    # Parameters:
    processor:
        the ```CmdExecutor``` to use when executing a ```GenericCommand```.

    cmd:
        a single or a recursive sequence of ```GenericCommand```s to execute

    # Raises:
        all raised Exceptions are forwarded to the caller.
    """

    def __single(cmd: GenericCommand):
        # if cmd.needs_gamemode:
        #     _change_mode_cmd: GenericCommand = CommandBuilder.game_mode(
        #         enter_gamemode=True
        #     )
        #     with _change_mode_cmd.lock:
        #         processor.input_queue.put(_change_mode_cmd)
        #         timeout_occured = not cmd.lock.wait(timeout=5)

        #     if timeout_occured:
        #         LOGGER.critical("Unable to aquire gamemode due to timeouts")
        #         raise RuntimeError("Unable to aquire gamemode")

        #     if cmd.execution_successful():
        #         LOGGER.critical("Unable to aquire gamemode due to hardware error")
        #         raise RuntimeError("Unable to aquire gamemode due to hardware error")

        with cmd.lock:
            processor.input_queue.put(cmd)
            timeout_occured: bool = not cmd.lock.wait(timeout=5)
        if not timeout_occured:
            if LOGGER_INFO_ENABLED:
                LOGGER.debug(
                    """
    Command execution successful.
    ID: %s
    Command: '%s'
    Result: '%s'""",
                    cmd.uuid,
                    str(cmd),
                    cmd.get_cmd_result_as_str(),
                )
        else:
            LOGGER.error(
                """
    Command execution timed out.
    ID: %s
    Command: '%s'""",
                cmd.uuid,
                str(cmd),
            )
            cmd.timed_out.set()

        # if cmd.needs_gamemode:
        #     _change_mode_cmd: GenericCommand = CommandBuilder.game_mode(
        #         enter_gamemode=False
        #     )
        #     with _change_mode_cmd.lock:
        #         processor.input_queue.put(_change_mode_cmd)
        #         timeout_occured = not cmd.lock.wait(timeout=5)

        #     if timeout_occured:
        #         LOGGER.critical("Unable to disable gamemode due to timeouts")
        #         raise RuntimeError("Unable to disable gamemode")

        #     if cmd.execution_successful():
        #         LOGGER.critical("Unable to disable gamemode due to hardware error")
        #         raise RuntimeError("Unable to disable gamemode due to hardware error")

        return

    def __multiple(_cmds: Union[GenericCommand, List[GenericCommand]]):
        if isinstance(_cmds, GenericCommand):
            __single(_cmds)
            return
        assert isinstance(_cmds, list), f"Expectedt list. Got '{type(_cmds)}'."
        for _cmd in _cmds:
            if isinstance(_cmd, GenericCommand):
                __single(_cmd)
            elif isinstance(_cmd, list):
                __multiple(_cmd)
            else:
                raise TypeError(
                    "Only GenericCommands and List[GenericCommand] are supported."
                )

    try:
        # processor.input_queue.put(cmd)
        __multiple(cmd)
    except KeyboardInterrupt as _k:
        if LOGGER_INFO_ENABLED:
            LOGGER.info("Encountered KeyboardInterrupt during shutdown.")
        raise _k
    except Exception as e:
        LOGGER.exception("Encountered unexpected Exception.")
        raise e


def execute_cmd(
    executor: CmdExecutor, cmd: Union[GenericCommand, List[GenericCommand]]
) -> Union[GenericCommand, List[GenericCommand]]:
    def __single(_cmd: GenericCommand):
        _cmd.is_valid()

    def __multiple(_cmd: Union[GenericCommand, List[GenericCommand]]):
        if isinstance(_cmd, GenericCommand):
            __single(_cmd)
        elif isinstance(_cmd, list):
            for _c in _cmd:
                __multiple(_c)
        else:
            raise TypeError(
                "Only GenericCommands and List[GenericCommand] are supported."
            )

    try:
        __multiple(cmd)
    except (AssertionError, AttributeError) as e:
        LOGGER.exception("LedConfig command not configured correctly")
        LOGGER.critical(e)
        raise e
    except Exception as e:
        LOGGER.exception("Encountered unexpected exception.")
        raise e
    else:
        execute_command_w_logging(processor=executor, cmd=cmd)
        return cmd


class CommandPlayer:
    """
    This class is to be used in combination with a ```CmdExecutor``` to execute ```GenericCommands```
    like songs in a playlist.

    TODO: document
    """

    def __init__(
        self,
        cmds: Sequence[
            Union[GenericCommand, List[GenericCommand]]
        ],  # the commands to play
        executor: CmdExecutor,  # the CmdExecutor to use to play commands
        repeat: bool = True,  # wether to repeat the passed playlist
        retries: int = 2,  # number of retries on failed command/command-groups
    ) -> None:
        self.playlist: Sequence[Union[GenericCommand, List[GenericCommand]]] = cmds
        """commands to play as nested list"""

        self.player: CmdExecutor = executor
        """the executor which interfaces with the hardware"""

        self.repeat: bool = repeat
        """if the commands should be repeated or not"""

        self.next_track: Optional[Union[GenericCommand, List[GenericCommand]]] = (
            None if not cmds else self.playlist[0]
        )
        """"the track which is going to be played next"""

        self.next_track_id: int = 0
        """the index of the next track; strating at 0"""

        self.timer: Optional[threading.Timer] = None
        """the timer object which leads to track execution"""

        self.__timer_start_time: Optional[float] = None
        """time as float when the last timer was started"""

        self.__delay_override: List[float] = []
        """stores how much time was left on the timer if player was paused in last position of list"""

        self.retries: int = retries
        """number of retries when a track fails to play"""

        self.__playing: bool = False
        """stores true if the player is currently running"""

        self.__paused: bool = False
        """stores true if the player is currently paused"""

        self.prev_results: Optional[Union[GenericCommand, List[GenericCommand]]] = None

    def __execute_cmd(self) -> None:
        def __check_if_execution_failed(
            _cmd: Union[GenericCommand, List[GenericCommand]]
        ) -> bool:
            def __single_success(_cmd: GenericCommand) -> None:
                try:
                    assert _cmd.execution_successful()
                except AssertionError as e:
                    # TODO implement error handling
                    raise e

            def __multiple_successes(
                _cmd: Union[GenericCommand, List[GenericCommand]]
            ) -> None:
                if isinstance(_cmd, GenericCommand):
                    __single_success(_cmd)
                elif isinstance(_cmd, list):
                    for _ in _cmd:
                        __multiple_successes(_)
                else:
                    raise AssertionError()

            try:
                __multiple_successes(_cmd)
            except Exception as e:
                LOGGER.exception(e)
                return True
            return False

        def __execute(
            _player: CmdExecutor, _cmd: Union[GenericCommand, List[GenericCommand]]
        ) -> bool:
            cmd_copy = cmd_carbon_copy(
                _cmd
            )  # reset object if it was already previously executed
            execute_command_w_logging(processor=_player, cmd=cmd_copy)  # type: ignore
            self.prev_results = cmd_copy  # type: ignore
            return __check_if_execution_failed(_cmd=cmd_copy)  # type: ignore

        if self.next_track is None:
            self.stop()

        failure_status: bool = __execute(self.player, self.next_track)  # type: ignore

        if not failure_status:
            self.next()
            return

        for _ in range(self.retries):
            LOGGER.critical("CommandPlayer unable to execute next track. Retrying.")
            if not __execute(self.player, self.next_track):  # type: ignore
                self.next()
                return

        LOGGER.critical("CommandPlayer unable to execute tracks. Now stopping.")

        self.stop()

        # TODO implement error handling and notifications

    def __start_timer(self, delay_override: Optional[float] = None) -> None:
        if not self.next_track:
            self.stop()
            return
        self.timer = threading.Timer(
            interval=delay_override
            if delay_override
            else CommandPlayer.__get_delay_of_cmd(self.next_track),
            function=self.__execute_cmd,
        )
        self.__timer_start_time = perf_counter()
        # self.__delay_override = []
        self.timer.start()

    def play(self) -> None:
        if not self.playlist:
            self.stop()
            return

        if self.__playing:
            self.__paused = False
            return

        if not self.next_track:
            self.next_track = self.playlist[0]
            self.next_track_id = 0

        self.__playing = True
        self.__paused = False
        self.__start_timer()

    def get_current_track_duration(self) -> float:
        if self.next_track is None:
            return -1
        return CommandPlayer.__get_delay_of_cmd(self.next_track)

    def get_progressed_time(self) -> float:
        assert self.next_track
        _t: float = 0.0
        if self.__timer_start_time:
            _t += perf_counter() - self.__timer_start_time

        if self.__delay_override:
            assert self.next_track
            _d: float = CommandPlayer.__get_delay_of_cmd(self.next_track)
            for _ in self.__delay_override:
                _t += _d - _
                _d = _

        return _t

    def pause(self) -> None:
        if not self.__playing:  # player is paused
            self.__playing = True
            self.__paused = False
            self.__start_timer(self.__delay_override[-1])
        else:  # player is running
            self.__playing = False
            self.__paused = True
            assert self.__timer_start_time
            assert self.next_track
            self.__delay_override.append(
                CommandPlayer.__get_delay_of_cmd(self.next_track)
                - self.get_progressed_time()
            )
            if self.timer:
                self.timer.cancel()
            self.__timer_start_time = None
            self.timer = None

    def stop(self) -> None:
        if self.timer:
            self.timer.cancel()
            self.timer = None
        self.__playing = False
        self.__paused = False
        self.next_track = None if not self.playlist else self.playlist[0]
        self.next_track_id = 0
        self.__delay_override = []
        self.__timer_start_time = None
        self.prev_results = None

    def next(self) -> None:
        self.__delay_override = []
        if not self.__playing:
            if (
                self.next_track_id is None
                or self.next_track_id >= len(self.playlist) - 1
            ):
                self.next_track_id = 0
            else:
                self.next_track_id += 1

            self.next_track = self.playlist[self.next_track_id]
            return

        if self.timer:
            self.timer.cancel()
            self.timer = None

        if self.next_track_id >= len(self.playlist) - 1:
            self.next_track_id = 0
            if not self.repeat:  # exit when playlist is over
                self.stop()
                return
        else:
            self.next_track_id += 1

        self.next_track = self.playlist[self.next_track_id]

        self.__start_timer()

    def previous(self) -> None:
        """
        if player is playing, current timer is stopped and a new timer for the previous track is
        started. In the case that the first track was currently playing, the last track is started.
        If, however, repeat is false, the player is stopped.
        """
        if not self.__playing:
            if self.next_track_id is None or self.next_track_id <= 0:
                self.next_track_id = len(self.playlist) - 1
            else:
                self.next_track_id -= 1

            self.next_track = self.playlist[self.next_track_id]
            return

        if self.timer:
            self.timer.cancel()
            self.timer = None

        if self.next_track_id >= len(self.playlist):
            self.next_track_id = len(self.playlist) - 1
            if self.repeat:  # exit when playlist is over
                self.stop()
                return
        else:
            self.next_track_id -= 1

        self.playlist[self.next_track_id]

        self.__start_timer()

    def toggle_repeat(self) -> bool:
        self.repeat = not self.repeat
        return self.repeat

    def is_repeating(self) -> bool:
        return self.repeat

    def next_command(self) -> Union[GenericCommand, List[GenericCommand]]:
        """
        returns the next track and its index in the playlist
        """
        return cmd_carbon_copy(self.next_track)  # type: ignore

    def next_command_idx(self) -> int:
        """
        returns the next track and its index in the playlist
        """
        return self.next_track_id

    def is_playing(self) -> bool:
        return True if self.__playing else False

    def is_paused(self) -> bool:
        return True if self.__paused else False

    @staticmethod
    def __get_delay_of_cmd(cmd: Union[GenericCommand, List[GenericCommand]]) -> float:
        """
        Returns time in seconds to wait before executing a command.
        Commands which are grouped and need to be executed directly one after the other are
        expected to be stored in a list. The delay of the (recursively) last element in said list
        is used.
        """

        def __multiple(_cmd: Union[GenericCommand, List[GenericCommand]]) -> float:
            if isinstance(_cmd, GenericCommand):
                return _cmd.delay_seconds
            elif isinstance(_cmd, ConsecutiveCommands):
                return _cmd.get_delay_seconds()
            elif isinstance(_cmd, list):
                return __multiple(_cmd[-1])
            raise AssertionError(
                f"Expected GenericCommand or list of GenericCommands and not '{type(_cmd)}'."
            )

        return __multiple(cmd)

    def get_playlist(self) -> Sequence[Union[GenericCommand, ConsecutiveCommands]]:
        return cmd_carbon_copy(self.playlist)  # type: ignore

    def set_playlist(
        self,
        playlist: Sequence[Union[GenericCommand, List[GenericCommand]]],
    ) -> None:
        self.playlist = playlist
        self.stop()
