import asyncio
import logging
from datetime import datetime, timezone
from functools import wraps
from celery.utils.log import get_task_logger
from sqlalchemy import delete

from app.tasks.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.auth.models import ActivationToken, PasswordResetToken

logger = get_task_logger(__name__)


def async_task_decorator(f):
    """
    Custom decorator that sets up an isolated event loop inside the Celery worker thread,
    allowing clean management of async database context lifecycles.
    """

    @wraps(f)
    def wrapper(*args, **kwargs):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(f(*args, **kwargs))
        finally:
            loop.close()

    return wrapper


@celery_app.task(name="app.tasks.worker.purge_expired_tokens_task")
@async_task_decorator
async def purge_expired_tokens_task():
    """
    Periodic task running via celery-beat. Sweeps the database to remove expired
    activation and password reset tokens that have outlived their 24-hour expiration window.
    """
    now = datetime.now(timezone.utc)
    logger.info("Starting automatic periodic purge of expired verification tokens...")

    async with AsyncSessionLocal() as session:
        async with session.begin():
            try:
                # 1. Purge expired activation links
                activation_stmt = delete(ActivationToken).where(ActivationToken.expires_at <= now)
                act_result = await session.execute(activation_stmt)

                # 2. Clean out old password tokens at the same time
                password_stmt = delete(PasswordResetToken).where(PasswordResetToken.expires_at <= now)
                pwd_result = await session.execute(password_stmt)

                logger.info(
                    f"Purge complete. Rows dropped: {act_result.rowcount} activation tokens, "
                    f"{pwd_result.rowcount} password reset tokens."
                )
            except Exception as e:
                logger.error(f"Failed to execute periodic purge token cleanup query: {str(e)}")
                raise


@celery_app.task(name="app.tasks.worker.send_transactional_email_task")
@async_task_decorator
async def send_transactional_email_task(recipient_email: str, subject: str, message_body: str):
    """
    Offloads heavy transactional email dispatches (e.g., registration activation links or
    Stripe payment receipts) to background threads to keep API response times minimal.
    """
    logger.info(f"Dispatching email to {recipient_email} with subject: '{subject}'")

    # Simulate SMTP processing overhead safely
    await asyncio.sleep(1.5)

    # In development, output directly to worker logs
    print(
        f"\n--- [OUTBOUND EMAIL] ---\nTo: {recipient_email}\nSubject: {subject}\nBody: {message_body}\n-----------------------\n")
    logger.info(f"Successfully sent email receipt to {recipient_email}")
    return True
