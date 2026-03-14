import logging

import uvicorn

from . import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("voice")


def main():
    logger.info("goolem-voice started")
    logger.info("  Senses: %s", config.SENSES_URL)
    logger.info("  Ollama: %s (model: %s)", config.OLLAMA_URL, config.OLLAMA_MODEL)
    logger.info("  History: max=%d, timeout=%ds", config.MAX_HISTORY, config.HISTORY_TIMEOUT)
    logger.info("  Vision: timeout=%ds, max_age=%ds", config.VISION_TIMEOUT, config.VISION_MAX_AGE)
    logger.info("  Memory: path=%s, user=%s, reload=%ds",
                config.MEMORY_PATH, config.MEMORY_USER or "(all)", config.MEMORY_RELOAD)
    logger.info("  Presence: %s, cooldown=%ds",
                "enabled" if config.PRESENCE_ENABLED else "disabled",
                config.PRESENCE_COOLDOWN)
    logger.info("  Faces: timeout=%ds, max_age=%ds",
                config.FACE_TIMEOUT, config.FACE_MAX_AGE)
    logger.info("  Motion: %s, threshold=%d, min_percent=%.1f%%",
                "enabled" if config.MOTION_ENABLED else "disabled",
                config.MOTION_THRESHOLD, config.MOTION_MIN_PERCENT)
    logger.info("  Search: %s (SearXNG: %s)",
                "enabled" if config.SEARCH_ENABLED else "disabled",
                config.SEARXNG_URL)
    logger.info("  Home Assistant: %s",
                "enabled" if config.HA_ENABLED else "disabled")
    logger.info("  Server: %s:%d", config.HOST, config.PORT)

    uvicorn.run(
        "voice.server:app",
        host=config.HOST,
        port=config.PORT,
        log_level="info",
    )


if __name__ == "__main__":
    main()
