"""WhatsApp Cloud API integration: outbound client, access control, and inbound webhook."""
from whatsapp.access_control import is_allowed_sender, normalize_phone_number
from whatsapp.client import OutboundMessenger, WhatsAppClient
from whatsapp.console_client import ConsoleWhatsAppClient
from whatsapp.models import InboundMessage
from whatsapp.webhook import create_webhook_router, parse_inbound_messages

__all__ = [
    "ConsoleWhatsAppClient",
    "InboundMessage",
    "OutboundMessenger",
    "WhatsAppClient",
    "create_webhook_router",
    "is_allowed_sender",
    "normalize_phone_number",
    "parse_inbound_messages",
]
