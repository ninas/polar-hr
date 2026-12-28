import logging
from functools import cache

import structlog

from src.utils import gcp_utils, config


@cache
def is_debug_logging_enabled(use_cloud_config=False):
    cfg = config.read_config()
    if cfg.get("use_cloud_config"):
        debug = gcp_utils.fetch_config("refresh_func/debug_logging") == "1"
    elif "debug_logging" in cfg:
        debug = cfg["debug_logging"]
    else:
        debug = False

    if debug:
        print("debug logging enabled")
    return debug


@cache
def log_level():
    return logging.DEBUG if is_debug_logging_enabled() else logging.INFO


@cache
def config_structlog(is_dev=False):
    def googlify(logger, method_name, event_dict):
        if "severity" not in event_dict:
            event_dict["severity"] = event_dict["level"].upper()
            del event_dict["level"]
        if "message" not in event_dict:
            event_dict["message"] = event_dict["event"]
            del event_dict["event"]
        return event_dict

    if is_dev:
        structlog.configure_once(
            processors=[
                structlog.processors.CallsiteParameterAdder(
                    [
                        structlog.processors.CallsiteParameter.PATHNAME,
                        structlog.processors.CallsiteParameter.FUNC_NAME,
                        structlog.processors.CallsiteParameter.LINENO,
                    ],
                ),
                structlog.dev.set_exc_info,
                structlog.processors.StackInfoRenderer(),
                structlog.processors.add_log_level,
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.dev.ConsoleRenderer(),
            ]
        )
    else:
        structlog.configure_once(
            wrapper_class=structlog.make_filtering_bound_logger(log_level()),
            processors=[
                structlog.processors.dict_tracebacks,
                structlog.processors.StackInfoRenderer(),
                structlog.processors.format_exc_info,
                structlog.processors.add_log_level,
                structlog.processors.CallsiteParameterAdder(
                    [
                        structlog.processors.CallsiteParameter.PATHNAME,
                        structlog.processors.CallsiteParameter.FUNC_NAME,
                        structlog.processors.CallsiteParameter.LINENO,
                    ],
                ),
                googlify,
                structlog.processors.JSONRenderer(),
            ],
        )


# Cached so that the handler is only added once
@cache
def enable_query_logging():
    logger = logging.getLogger("peewee")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(logging.StreamHandler())
    # The function server's root logger would print each query again
    logger.propagate = False


@cache
def new_logger(name=None, is_dev=False):
    if is_dev or is_debug_logging_enabled():
        enable_query_logging()
    if name is not None:
        structlog.contextvars.bind_contextvars(run_reason=name)
    config_structlog(is_dev)
    return structlog.get_logger()
