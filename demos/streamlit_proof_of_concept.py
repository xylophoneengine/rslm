import os
import sys
import logging
import random
# import threading
from time import sleep
import streamlit as st
from typing import Optional


sys.path.append(os.getcwd())
try:
    from led_command_lib import GenericCommand
    # from led_command_lib.common import Info
    # from led_command_lib.fake_test_lib import FakeCustomCommand
    from led_interface import (
        CmdExecutor,
        HWInterface,
        LedControl,
        # create_command_execution_thread
    )
    from streamlit_server_state import (
        server_state,
        force_rerun_bound_sessions,
        server_state_lock
    )
except ImportError:
    sys.exit(-1)

logging.getLogger(__name__).addHandler(logging.NullHandler())
logging.basicConfig(level=logging.DEBUG)


def hw_response_simulator(hw: HWInterface, cmd_str: GenericCommand) -> str:
    try:
        sleep(0.1 * random.randint(1, 10))  # simulate delay
        logging.info(
            """
    finished processing %s.
    now waiting for 5 seconds to simulate things going sloow""",
            cmd_str.uuid
        )
        sleep(5)
        if cmd_str.timed_out.is_set():
            return cmd_str
        _: str = cmd_str.get_executable_string()
        cmd_str.set_cmd_result(
            ''.join(random.sample(str(_), len(str(_))))
        )  # random string response
        return cmd_str
    except KeyboardInterrupt as _k:
        raise _k
    except Exception as e:
        raise e


def get_processor() -> Optional[CmdExecutor]:
    return server_state["background_thread"]


def init_processor() -> None:
    with server_state_lock["background_thread"]:
        if "background_thread" not in server_state:
            print("####")
            server_state["background_thread"] = CmdExecutor(
                # hw_response_callable=hw_response_simulator,
                config_file="./hw_config.toml"
            )
    return server_state["background_thread"]


def start_processor() -> None:
    if "background_thread" not in server_state:
        return
    with server_state_lock["background_thread"]:
        p: CmdExecutor = server_state["background_thread"]
        if not p.running:
            with st.spinner("Starting processor"):
                p.start_processing_thread()
                sleep(2)
            force_rerun_bound_sessions("background_thread")


def stop_processor() -> None:
    if "background_thread" not in server_state:
        return
    with server_state_lock["background_thread"]:
        p: CmdExecutor = server_state["background_thread"]
        if p.running:
            with st.spinner('Shutting down processor'):
                p.stop_processing_thread()
                sleep(2)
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


def main_streamlit():
    # st.text(str(list(server_state)))
    st.title('Proof Of Concept')
    if get_processor().running:
        if st.button("Stop"):
            stop_processor()
        if st.button("Submit task"):
            with st.spinner('Executing Command'):
                ledControl = LedControl(cmd_executor=get_processor())
                cmd: GenericCommand = ledControl.info()
                if not cmd:
                    st.error("Execution failed")
                else:
                    st.write(cmd.get_cmd_result_as_dict())
                    st.write(cmd.get_cmd_result_as_str())
    else:
        if st.button("Start"):
            start_processor()


def main():
    init_processor()
    main_streamlit()


if __name__ == "__main__":
    main()
