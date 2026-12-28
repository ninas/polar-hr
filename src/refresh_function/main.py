import json

from src.polar_api.polar_api import PolarAPI
from polar import ProcessData

from src.utils import gcp_utils, log


def _refresh(logger):
    logger.info("Starting refresh run")
    api = PolarAPI(logger)
    data = api.exercises

    if len(data) > 0:
        logger.debug(
            "Polar API returned workouts",
            workouts=[workout.as_dict_for_logging() for workout in data],
        )

        p = ProcessData(logger)
        workouts = p.map_data(data)

        logger.debug(
            "Workouts to be saved",
            workouts=[workout.as_dict_for_logging() for workout in workouts],
        )

        p.save_to_db(workouts)
    else:
        logger.info("No workouts returned by the API", api_response=api)

    logger.info("Completed run")


def http(request, is_dev=False):
    logger = log.new_logger("refresh", is_dev)
    status = 200
    try:
        _refresh(logger)
    except Exception:
        # Log it ourselves so that the traceback has a severity
        logger.exception("Refresh run failed")
        status = 500

    response = {"statusCode": status, "body": ""}
    return json.dumps(response, indent=4), status


if __name__ == "__main__":
    http(None, True)
