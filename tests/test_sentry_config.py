import json
import logging
import unittest
from unittest.mock import patch

import sentry_sdk
from sentry_sdk.transport import Transport

from bot.internal.sentry_config import init_sentry


class RecordingTransport(Transport):
    def __init__(self):
        super().__init__()
        self.envelopes = []

    def capture_envelope(self, envelope):
        self.envelopes.append(envelope)


class SentryReportingTests(unittest.TestCase):
    def setUp(self):
        self.transport = RecordingTransport()
        self.previous_client = sentry_sdk.get_client()
        self.scope = sentry_sdk.isolation_scope()
        self.scope.__enter__()
        # Replace only delivery: exercise the real SDK without sending test events.
        with patch("sentry_sdk.client.make_transport", return_value=self.transport):
            init_sentry("https://public@example.invalid/1")
        self.client = sentry_sdk.get_client()
        self.addCleanup(self.restore_sentry)

    def restore_sentry(self):
        self.client.close()
        sentry_sdk.get_global_scope().set_client(self.previous_client)
        self.scope.__exit__(None, None, None)

    def events(self):
        sentry_sdk.flush()
        return [event for envelope in self.transport.envelopes if (event := envelope.get_event())]

    def test_error_logs_create_events_with_info_breadcrumbs_but_no_log_stream(self):
        logger = logging.getLogger("sentry_migration_test")
        previous_level = logger.level
        logger.setLevel(logging.INFO)
        self.addCleanup(logger.setLevel, previous_level)

        logger.info("operation started")
        self.assertEqual(self.events(), [])
        logger.error("operation failed")

        events = self.events()
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["level"], "error")
        self.assertTrue(
            any(crumb.get("message") == "operation started" for crumb in events[0]["breadcrumbs"]["values"])
        )
        self.assertFalse(
            any(item.headers.get("type") == "log" for envelope in self.transport.envelopes for item in envelope.items)
        )

    def test_exception_locals_are_scrubbed(self):
        def fail():
            token = "test-sensitive-value"
            raise ValueError("example failure", bool(token))

        try:
            fail()
        except ValueError:
            sentry_sdk.capture_exception()

        event = self.events()[0]
        self.assertEqual(event["exception"]["values"][-1]["type"], "ValueError")
        frames = event["exception"]["values"][-1]["stacktrace"]["frames"]
        frame = next(frame for frame in frames if frame["function"] == "fail")
        self.assertNotIn("test-sensitive-value", json.dumps(frame.get("vars", {})))

    def test_explicit_messages_preserve_tags_without_adding_stacktraces(self):
        with sentry_sdk.new_scope() as scope:
            scope.set_tag("slide_type", "example")
            sentry_sdk.capture_message("missing reply", level="warning")

        event = self.events()[0]
        self.assertEqual(event["level"], "warning")
        self.assertEqual(event["tags"]["slide_type"], "example")
        self.assertNotIn("threads", event)
        self.assertNotIn("stacktrace", event)


if __name__ == "__main__":
    unittest.main()
