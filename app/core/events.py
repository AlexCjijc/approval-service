# app/core/events.py
import logging
from typing import Dict, Any
from datetime import datetime
import json

logger = logging.getLogger(__name__)


class EventPublisher:
    """
    Event publisher for integration with other services.
    In production, this would publish to message queue (RabbitMQ, Kafka, etc.)
    """

    async def publish(self, event_type: str, data: Dict[str, Any]):
        """
        Publish an event.
        For now, just log it. In production, send to message broker.
        """
        # Sanitize data - remove secrets, tokens, emails, etc.
        sanitized = self._sanitize_event_data(data)

        event = {
            "event_type": event_type,
            "timestamp": datetime.utcnow().isoformat(),
            "data": sanitized
        }

        # Log event (in production, publish to queue)
        logger.info(f"Event published: {json.dumps(event)}")

        # TODO: Implement actual event publishing
        # await self.queue.publish(exchange="approval", routing_key=event_type, body=event)

        return event

    def _sanitize_event_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Remove sensitive information from event data.
        """
        sensitive_fields = {
            'email', 'password', 'token', 'secret', 'key', 'url',
            'storage_key', 'signed_url', 'provider_url', 'payload'
        }

        sanitized = {}
        for key, value in data.items():
            if key.lower() in sensitive_fields:
                sanitized[key] = "[REDACTED]"
            elif isinstance(value, dict):
                sanitized[key] = self._sanitize_event_data(value)
            elif isinstance(value, list):
                sanitized[key] = [
                    self._sanitize_event_data(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                sanitized[key] = value

        return sanitized