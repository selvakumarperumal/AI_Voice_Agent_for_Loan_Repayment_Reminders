"""
AI Voice Agent for Loan Repayment Reminders
Calls users to remind them of their upcoming loan repayments."""

import asyncio
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from livekit.plugins import aws, google, deepgram, silero
from livekit.agents import AgentSession, Agent
from livekit import agents, api
from livekit.protocol import sip as sip_protocol
from typing import List
from pydantic import BaseModel
from datetime import datetime, timedelta

# Load environment variables from .env file
load_dotenv("./.env")

# Configuration settings for the agent
class Settings(BaseSettings):

    DEEPGRAM_API_KEY: str
    
    GEMINI_API_KEY: str
    GEMINI_MODEL_NAME: str

    AWS_SECRET_ACCESS_KEY: str
    AWS_ACCESS_KEY_ID: str
    AWS_DEFAULT_REGION: str

    TWILIO_SIP_DOMAIN: str
    TWILIO_PHONE_NUMBER: str
    TWILIO_SIP_USERNAME: str
    TWILIO_SIP_PASSWORD: str

    LIVEKIT_API_KEY: str
    LIVEKIT_API_SECRET: str
    LIVEKIT_URL: str

settings = Settings()

# Mock Customer Database
class Customer(BaseModel):
    id: int = None
    name: str
    phone_number: str
    loan_amount: float
    emi_amount: float
    due_date: str
    auto_pay_enabled: bool
    last_contact:str=None
    payment_status:str="Pending"

customers_db: List[Customer] = [
    Customer(
        id=1,
        name="John Doe",
        phone_number="+919123561817",
        loan_amount=5000.0,
        emi_amount=500.0,
        due_date="2025-11-25",
        auto_pay_enabled=False
    ),
    Customer(
        id=2,
        name="Jane Smith",
        phone_number="+919123561817",
        loan_amount=10000.0,
        emi_amount=1000.0,
        due_date="2025-11-24",
        auto_pay_enabled=True
    ),
    Customer(
        id=3,
        name="Alice Johnson",
        phone_number="+919123561817",
        loan_amount=7500.0,
        emi_amount=750.0,
        due_date="2025-11-26",
        auto_pay_enabled=False
    ),
    Customer(
        id=4,
        name="Bob Brown",
        phone_number="+919123561817",
        loan_amount=12000.0,
        emi_amount=1200.0,
        due_date="2025-11-27",
        auto_pay_enabled=True
    ),
]

def get_customers_with_upcoming_payments(days_ahead: int) -> List[Customer]:
    # In a real application, this would query a database

    """Fetch customers with upcoming payments within the next 'days_ahead' days."""
    target_date = (datetime.now() + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
    upcoming_customers = [customer for customer in customers_db if customer.due_date <= target_date]
    return upcoming_customers

def update_customer_contact_status(customer_id: int, status: str):
    # In a real application, this would update a database record

    """Update the contact status of a customer."""
    for customer in customers_db:
        if customer.id == customer_id:
            customer.last_contact = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            customer.payment_status = status
            break

class LoanRepaymenReminderAgent(Agent):
    """Agent to handle loan repayment reminders."""

    def __init__(self, customer: Customer):
        self.customer = customer

        instructions = f"""
        You are a helpful assistant on a phone call.
        You are calling from SSSSSTATE BANK's customer service.

        CUSTOMER DETAILS:
        Name: {customer.name}
        Loan Amount: {customer.loan_amount}
        EMI Amount: {customer.emi_amount}
        Due Date: {customer.due_date}
        Auto Pay Enabled: {customer.auto_pay_enabled}

        TASK:
        1. Greet customer professionally.
        2. Remind them of their upcoming loan repayment.
        3. If auto-pay is enabled, confirm the payment will be deducted automatically.
        4. If auto-pay is not enabled, politely ask if they would like to set it up now.
        5. Offer to reschedule the payment if they are facing difficulties.
        6. Keep call under 2 minutes.
        7. Thank them for their time and end the call.
        8. Be empathetic and helpful throughout the conversation.
        9. After the call, update the payment status as 'Contacted' or 'Rescheduled' based on the conversation.
        10. If the customer agrees to set up auto-pay, update the status to 'Auto-Pay Set Up'.
        11. If the customer requests rescheduling, update the status to 'Rescheduled'.
        12. If the customer is not reachable, update the status to 'Not Reachable'.

        STYLE:
        - Professional and courteous tone.
        - Clear and concise communication.
        - Use simple language that is easy to understand.
        - No emojis or special characters.
        """

        super().__init__(
            instructions=instructions,
        )

# Create new SIP trunk if not exists
async def create_outbound_sip_trunk_if_not_exists() -> str:
    
    livekit_api = api.LiveKitAPI(
        api_key=settings.LIVEKIT_API_KEY,
        api_secret=settings.LIVEKIT_API_SECRET,
        url=settings.LIVEKIT_URL,
    )

    try:
        # List existing trunks
        list_request = sip_protocol.ListSIPOutboundTrunkRequest()
        existing_trunks = await livekit_api.sip.list_sip_outbound_trunk(list=list_request)
        
        # Check if trunk already exists
        for trunk in existing_trunks.items:
            if trunk.name == "LoanRepaymentTrunk":
                print("SIP Trunk already exists.")
                print(f"Using existing trunk: {trunk.sip_trunk_id}")
                return trunk.sip_trunk_id
            
        print("Creating new SIP Trunk...")
        new_trunk_info = sip_protocol.SIPOutboundTrunkInfo(
            name="LoanRepaymentTrunk",
            address=settings.TWILIO_SIP_DOMAIN,
            numbers=[settings.TWILIO_PHONE_NUMBER],
            auth_password=settings.TWILIO_SIP_PASSWORD,
            auth_username=settings.TWILIO_SIP_USERNAME,
        )

        create = sip_protocol.CreateSIPOutboundTrunkRequest(
            trunk=new_trunk_info
        )

        trunk = await livekit_api.sip.create_sip_outbound_trunk(create)
        print("New SIP Trunk created.")
        print(f"Trunk ID: {trunk.sip_trunk_id}")
        new_trunk_id = trunk.sip_trunk_id

        return new_trunk_id
    finally:
        await livekit_api.aclose()


async def make_outbound_call(customer: Customer, trunk_id: str):
    """Make an outbound call to the customer."""

    livekit_api = api.LiveKitAPI(
        api_key=settings.LIVEKIT_API_KEY,
        api_secret=settings.LIVEKIT_API_SECRET,
        url=settings.LIVEKIT_URL,
    )

    try:
        print(f"\nCalling {customer.name} at {customer.phone_number}...")

        room_name = f"loan_repayment_reminder_room-{customer.id}"

        await livekit_api.sip.create_sip_participant(
            create=sip_protocol.CreateSIPParticipantRequest(
                sip_trunk_id=trunk_id,
                sip_call_to=customer.phone_number,
                room_name=room_name,
                participant_identity=f"customer-{customer.id}",
                participant_name=customer.name,
                krisp_enabled=True,
            )
        )

        print(f"Call initiated for {customer.name}")

    except Exception as e:
        print(f"Call failed for {customer.name}: {e}")
        update_customer_contact_status(customer.id, "failed")
    finally:
        await livekit_api.aclose()


# ============================================================================
# AGENT ENTRYPOINT
# ============================================================================
async def entrypoint(ctx: agents.JobContext):
    """Handle outbound reminder call"""
    
    # Extract customer info from room name
    customer_id_str = ctx.room.name.split("-")[-1]
    try:
        customer_id = int(customer_id_str)
    except ValueError:
        print(f"Invalid customer ID: {customer_id_str}")
        return
    
    customer = next((c for c in customers_db if c.id == customer_id), None)
    
    if not customer:
        print(f"Customer not found: {customer_id}")
        return
    
    print(f"Starting call for {customer.name} ({customer.phone_number})")
    
    await ctx.connect(auto_subscribe=agents.AutoSubscribe.AUDIO_ONLY)
    
    participant = await ctx.wait_for_participant()
    print(f"Connected: {participant.identity}")
    
    # Initialize AI session
    session = AgentSession(
        stt=deepgram.STT(api_key=settings.DEEPGRAM_API_KEY),
        llm=google.LLM(
            model=settings.GEMINI_MODEL_NAME,
            api_key=settings.GEMINI_API_KEY
        ),
        tts=aws.TTS(
            api_key=settings.AWS_ACCESS_KEY_ID,
            api_secret=settings.AWS_SECRET_ACCESS_KEY,
            region=settings.AWS_DEFAULT_REGION,
            voice="Joanna"
        ),
        vad=silero.VAD.load(),
    )
    
    await session.start(room=ctx.room, agent=LoanRepaymenReminderAgent(customer))
    
    await asyncio.sleep(0.5)
    
    # Opening greeting
    greeting = f"Hello, this is calling from SSSSSTATTTTTU Bank Manager. Am I speaking with {customer.name}?"
    await session.generate_reply(instructions=greeting)
    
    # Update contact log
    update_customer_contact_status(customer.id, "contacted")
    
    print(f"Call active with {customer.name}")


# ============================================================================
# CAMPAIGN RUNNER
# ============================================================================
async def run_reminder_campaign():
    """Make calls to all customers with upcoming EMIs"""
    
    # Get customers due soon
    customers = get_customers_with_upcoming_payments(days_ahead=7)
    
    if not customers:
        print("No customers due for reminder calls")
        return
    
    print(f"\nFound {len(customers)} customers for reminder calls")
    for c in customers:
        print(f"  - {c.name}: Rs {c.emi_amount:,.0f} due on {c.due_date}")
    
    # Setup trunk (save trunk_id for reuse)
    trunk_id = await create_outbound_sip_trunk_if_not_exists()
    
    # Make calls with delays
    for customer in customers:
        await make_outbound_call(customer, trunk_id)
        break
        await asyncio.sleep(5)  # Wait between calls
    
    print("\nCampaign complete!")
    print("\nRESULTS:")
    for c in customers_db:
        print(f"  {c.name}: {c.payment_status}")


# ============================================================================
# RUN
# ============================================================================
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "agent":
        # Run as agent worker: python loan_agent.py agent
        sys.argv.pop(1)
        agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))
    elif len(sys.argv) > 1 and sys.argv[1] == "setup":
        # Setup trunk only: python loan_agent.py setup
        asyncio.run(create_outbound_sip_trunk_if_not_exists())
    else:
        # Run campaign: python loan_agent.py
        asyncio.run(run_reminder_campaign())
