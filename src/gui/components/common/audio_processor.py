        except Exception as exc:
            logger.exception(f"Audio processing error: {exc}")
            self._signals.error.emit(str(exc))

    def start(self) -> None:
        self._input.set_callback(self._on_audio)
        if self._voocoder_settings.enabled:
            self._audio_output.start()
        self._input.start()

    def stop(self) -> None:
        self._input.stop()
        self._audio_output.close()   # idempotent; safe even if never started
