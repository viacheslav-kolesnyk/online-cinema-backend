import asyncio
from datetime import datetime, timezone
from celery.utils.log import get_task_logger
from sqlalchemy import delete

from app.tasks.celery_app import celery_app
from app.database import AsyncSessionLocal
from app.auth.models import ActivationToken, PasswordResetToken

logger = get_task_logger(__name__)


def run_async_job(coro):
    """
    Helper function to safely manage an isolated, dedicated database loop
    for synchronous worker runtime worker thread components.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        # If an event loop is running (like inside Pytest), schedule it smoothly
        return asyncio.ensure_future(coro)
    else:
        # Standard Celery worker background thread isolation lifecycle
        return asyncio.run(coro)


@celery_app.task(name="app.tasks.worker.purge_expired_tokens_task")
def purge_expired_tokens_task():
    """Periodic task running via celery-beat using our isolated async manager."""

    async def _execute_purge():
        now = datetime.now(timezone.utc)
        logger.info("Starting automatic periodic purge of expired verification tokens...")
        async with AsyncSessionLocal() as session:
            async with session.begin():
                activation_stmt = delete(ActivationToken).where(ActivationToken.expires_at <= now)
                act_result = await session.execute(activation_stmt)

                password_stmt = delete(PasswordResetToken).where(PasswordResetToken.expires_at <= now)
                pwd_result = await session.execute(password_stmt)

                logger.info(
                    f"Purge complete. Rows dropped: {act_result.rowcount} activation tokens, "
                    f"{pwd_result.rowcount} password reset tokens."
                )
    return run_async_job(_execute_purge())


# Drop the async decorator here since sending transactional emails is un-bound I/O
@celery_app.task(name="app.tasks.worker.send_transactional_email_task")
def send_transactional_email_task(recipient_email: str, subject: str, message_body: str):
    """
    Standard synchronous task handler that doesn't conflict with Pytest's async database loops.
    """
    logger.info(f"Dispatching email to {recipient_email} with subject: '{subject}'")

    # Simple output mapping
    print(
        f"\n--- [OUTBOUND EMAIL] ---\n"
        f"To: {recipient_email}\n"
        f"Subject: {subject}\n"
        f"Body: {message_body}\n"
        f"-----------------------\n"
    )
    logger.info(f"Successfully sent email receipt to {recipient_email}")
    return True
