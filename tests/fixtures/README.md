# Speech test fixture

`jfk.flac` is the speech fixture used by the OpenAI Whisper project's own transcription regression test. The fixture is used only by the local video pipeline test to verify that CPU transcription yields timed words; it is not user footage. The upstream test checks that the transcript includes “my fellow Americans,” “your country,” and “do for you.”

Upstream reference: <https://github.com/openai/whisper/blob/main/tests/test_transcribe.py>
