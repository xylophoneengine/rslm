from fastapi import APIRouter as _APIRouter

import led_interface.gui.rest_api._main as _main

api: _APIRouter = _main.router
