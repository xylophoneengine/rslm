import os
import sys
import logging
import time

# import threading
from time import sleep
import streamlit as st
from typing import List, Optional, Union

from led_interface import BaseHardwareSimulatorClass


sys.path.append(os.getcwd())
try:
    from led_command_lib import GenericCommand, GenericCommandBuilder

    # from led_command_lib.common import Info
    from led_command_lib.fake_test_lib import FakeCommand
    from led_interface import (
        CmdExecutor,
        LedControl,
        hw_response_simulator,
        # create_command_execution_thread
    )
    from streamlit_server_state import (
        server_state,
        force_rerun_bound_sessions,
        server_state_lock,
    )
except ImportError:
    sys.exit(-1)

logging.getLogger(__name__).addHandler(logging.NullHandler())
logging.basicConfig(level=logging.DEBUG)


SIMULATE_ONLY: bool = False
SIMCLASS_A = FakeCommand
SIMCLASS_A_params = 12


class SimulatedHardware(BaseHardwareSimulatorClass):
    def close_port(self):
        ...

    def execute(
        self,
        cmd_str: Union[str, List[str]],
    ) -> Optional[Union[str, List[Optional[str]]]]:
        ...


def get_processor() -> CmdExecutor:
    return server_state["background_thread"]


def init_processor() -> None:
    with server_state_lock["background_thread"]:
        sleep(0.5)
        if "background_thread" not in server_state:
            print("####")
            server_state["background_thread"] = CmdExecutor(
                hw_interface=SimulatedHardware() if SIMULATE_ONLY else None,  # type: ignore
                hw_response_callable=hw_response_simulator if SIMULATE_ONLY else None,
                config_file="./hw_config.toml",
            )
        sleep(0.5)
    return server_state["background_thread"]


def start_processor() -> None:
    if "background_thread" not in server_state:
        return
    with server_state_lock["background_thread"]:
        sleep(0.5)
        p: CmdExecutor = server_state["background_thread"]
        if not p.running:
            with st.spinner("Starting processor"):
                p.start_processing_thread()
                sleep(1)
            force_rerun_bound_sessions("background_thread")


def stop_processor() -> None:
    if "background_thread" not in server_state:
        return
    with server_state_lock["background_thread"]:
        sleep(0.5)
        p: CmdExecutor = server_state["background_thread"]
        if p.running:
            with st.spinner("Shutting down processor"):
                p.stop_processing_thread()
                sleep(0.5)
            force_rerun_bound_sessions("background_thread")


# def main_streamlit():
#     # st.text(str(list(server_state)))
#     st.title('Proof Of Concept')
#     if get_processor().running:
#         if st.button("Stop"):
#             stop_processor()
#         if st.button("Submit task"):
#             # cmd: GenericCommand = FakeCustomCommand()
#             # cmd.set_string("d")
#             # cmd.set_integer(1000)
#             cmd: GenericCommand = Info()
#             with st.spinner('Executing Command'):
#                 _t: threading.Thread = create_command_execution_thread(
#                     processor=get_processor(),
#                     cmd=cmd
#                 )
#                 _t.start()
#                 _t.join()
#                 st.write(cmd.get_cmd_result_as_dict())
#                 st.write(cmd.get_cmd_result_as_str())
#     else:
#         if st.button("Start"):
#             start_processor()


def print_cmd_result(
    cmds: Union[
        GenericCommand,
        List[GenericCommand],
        List[Union[GenericCommand, List[GenericCommand]]],
    ]
):
    def __single(cmd):
        assert isinstance(cmd, GenericCommand)
        if not cmd.get_cmd_result_as_dict():
            st.error("Execution failed")
        else:
            st.write(cmd.get_cmd_result_as_dict())

    def __multiple(cmd):
        if isinstance(cmd, GenericCommand):
            __single(cmd)
            return
        assert isinstance(cmd, list)
        for _c in cmd:
            if isinstance(_c, GenericCommand):
                __single(_c)
            elif isinstance(_c, list):
                __multiple(_c)

    __multiple(cmds)


def main_streamlit():
    # st.text(str(list(server_state)))
    st.title("Proof Of Concept")
    if get_processor().running:
        if st.button("Stop"):
            stop_processor()
        if st.button("Submit Batch Task"):
            with st.spinner("Executing Multiple Commands"):
                ledControl = LedControl(cmd_executor=get_processor())

                cmds: List[Union[GenericCommand, List[GenericCommand]]] = [
                    GenericCommandBuilder.info()
                    if not SIMULATE_ONLY
                    else SIMCLASS_A(SIMCLASS_A_params)
                    for i in range(2)
                ]
                cmds.append(
                    [
                        GenericCommandBuilder.info()
                        if not SIMULATE_ONLY
                        else SIMCLASS_A(SIMCLASS_A_params)
                        for i in range(2)
                    ]
                )
                cmds.append(
                    GenericCommandBuilder.game_mode_status()
                    if not SIMULATE_ONLY
                    else SIMCLASS_A(SIMCLASS_A_params)
                )
                # cmd: GenericCommand = ledControl.info()

                st.write("Sent Commands:")
                st.write(cmds)

                a = time.perf_counter()
                ledControl.execute_pre_constructed_cmd(cmds)  # type: ignore
                a = time.perf_counter() - a

                st.write(f"Received Results after {a} seconds:")
                if not cmds:
                    st.error("Execution failed")
                else:
                    print_cmd_result(cmds)
        if st.button("Submit Single Task"):
            with st.spinner("Executing Single Command"):
                ledControl = LedControl(cmd_executor=get_processor())
                cmd: GenericCommand = (
                    GenericCommandBuilder.info()
                    if not SIMULATE_ONLY
                    else SIMCLASS_A(SIMCLASS_A_params)
                )

                st.write("Sent Commands:")
                st.write(cmd)

                a = time.perf_counter()
                ledControl.execute_pre_constructed_cmd(cmd)
                a = time.perf_counter() - a

                st.write(f"Received Results after {a} seconds:")
                if not cmd:
                    st.error("Execution failed")
                else:
                    print_cmd_result(cmd)

    else:
        if st.button("Start"):
            start_processor()


def main():
    init_processor()
    main_streamlit()


if __name__ == "__main__":
    main()
