import discord
from discord.ext import commands
from discord.ui import View, Button
import time

# =====================
# CONFIG
# =====================

TOKEN = "your_token_here"

TICKET_CATEGORY = "Tickets"
STAFF_ROLE_NAME = "Staff"
LOG_CHANNEL_NAME = "ticket-log"

SLIP_IMAGE_PATH = "images/slip.png"
BANNER_IMAGE_PATH = "images/banner.gif"

COOLDOWN_SECONDS = 60

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# =====================
# MEMORY
# =====================

active_tickets = {}
ticket_cooldown = {}

# =====================
# READY
# =====================

@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")

# =====================
# CLOSE TICKET
# =====================

class CloseTicketView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="❌ ปิด Ticket", style=discord.ButtonStyle.danger)
    async def close(self, interaction: discord.Interaction, button: Button):

        channel = interaction.channel
        guild = interaction.guild
        user_id = interaction.user.id

        log_channel = discord.utils.get(guild.text_channels, name=LOG_CHANNEL_NAME)
        if log_channel:
            await log_channel.send(
                f"📁 Ticket `{channel.name}` ถูกปิดโดย {interaction.user.mention}"
            )

        active_tickets.pop(user_id, None)

        await interaction.response.send_message(
            "🗑️ Ticket ถูกปิดแล้ว",
            ephemeral=True
        )

        await channel.delete()

# =====================
# PAYMENT CONFIRM
# =====================

class PaymentConfirmView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="💳 ชำระแล้ว / ส่งสลิปแล้ว", style=discord.ButtonStyle.success)
    async def confirm(self, interaction: discord.Interaction, button: Button):

        guild = interaction.guild
        channel = interaction.channel

        staff_role = discord.utils.get(guild.roles, name=STAFF_ROLE_NAME)

        if staff_role:
            await interaction.response.send_message(
                f"📢 {staff_role.mention} ลูกค้าแจ้งชำระเงินแล้ว!",
            )
        else:
            await interaction.response.send_message(
                "📢 แจ้งชำระเงินแล้ว รอแอดมินตรวจสอบครับ 🙏"
            )

        log_channel = discord.utils.get(guild.text_channels, name=LOG_CHANNEL_NAME)
        if log_channel:
            await log_channel.send(
                f"💰 {interaction.user.mention} แจ้งชำระเงินใน `{channel.name}`"
            )

# =====================
# COURSE SELECT
# =====================

class CourseTypeView(View):
    def __init__(self):
        super().__init__(timeout=None)

        play_btn = Button(
            label="🎮 คอสแบบจับจอยเล่น",
            style=discord.ButtonStyle.success
        )

        guide_btn = Button(
            label="📘 คู่มือใช้จอย",
            style=discord.ButtonStyle.primary
        )

        async def send_slip(interaction: discord.Interaction, course_name: str):

            file = discord.File(SLIP_IMAGE_PATH)

            await interaction.response.send_message(
                f"💸 คุณเลือก **{course_name}**\n"
                "กรุณาโอนเงินตาม QR ด้านล่าง แล้วกดปุ่มแจ้งชำระ 👇",
                file=file,
                view=PaymentConfirmView()
            )

        async def play_callback(interaction: discord.Interaction):
            await send_slip(interaction, "คอสแบบจับจอยเล่น")

        async def guide_callback(interaction: discord.Interaction):
            await send_slip(interaction, "คู่มือใช้จอย")

        play_btn.callback = play_callback
        guide_btn.callback = guide_callback

        self.add_item(play_btn)
        self.add_item(guide_btn)

# =====================
# OPEN TICKET
# =====================

class OpenTicketView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🎫 เปิด Ticket", style=discord.ButtonStyle.green)
    async def open_ticket(self, interaction: discord.Interaction, button: Button):

        now = time.time()
        user_id = interaction.user.id
        guild = interaction.guild

        last = ticket_cooldown.get(user_id, 0)
        if now - last < COOLDOWN_SECONDS:
            remain = int(COOLDOWN_SECONDS - (now - last))
            return await interaction.response.send_message(
                f"⏳ กรุณารอ {remain} วินาทีก่อนเปิด Ticket ใหม่",
                ephemeral=True
            )

        ticket_cooldown[user_id] = now

        if user_id in active_tickets:
            channel = guild.get_channel(active_tickets[user_id])
            if channel:
                return await interaction.response.send_message(
                    f"❗ คุณมี Ticket เปิดอยู่แล้ว: {channel.mention}",
                    ephemeral=True
                )
            else:
                active_tickets.pop(user_id)

        category = discord.utils.get(guild.categories, name=TICKET_CATEGORY)
        if not category:
            category = await guild.create_category(TICKET_CATEGORY)

        staff_role = discord.utils.get(guild.roles, name=STAFF_ROLE_NAME)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)
        }

        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        channel = await guild.create_text_channel(
            name=f"ticket-{interaction.user.name}",
            category=category,
            overwrites=overwrites
        )

        active_tickets[user_id] = channel.id

        await interaction.response.send_message(
            f"🎫 Ticket ถูกสร้างแล้ว: {channel.mention}",
            ephemeral=True
        )

        if staff_role:
            await channel.send(f"📢 {staff_role.mention} มี Ticket ใหม่!")

        await channel.send(
            f"สวัสดี {interaction.user.mention}! 👋\n"
            "เลือกประเภทคอสที่ต้องการ:",
            view=CourseTypeView()
        )

        await channel.send(
            "เมื่อดำเนินการเสร็จแล้ว สามารถกดปุ่มด้านล่างเพื่อปิด Ticket 👇",
            view=CloseTicketView()
        )

# =====================
# SETUP ORDER PAGE
# =====================

@bot.command()
@commands.has_permissions(administrator=True)
async def setup(ctx):

    embed = discord.Embed(
        title="🎮 สมัครคอสสอนเล่นเกมด้วยจอย",
        description=(
            "**กรุณาตัดสินใจก่อนกด Ticket หากตั้งใจสมัครคอสจริงครับ**\n\n"
            "• งดกด Ticket เล่น หากยังไม่แน่ใจว่าจะสมัคร\n"
            "• หากไม่มีการตอบกลับภายใน 5 ชั่วโมง ทางร้านขออนุญาตปิด Ticket\n\n"
            "**วิธีสมัครคอส**\n"
            "🎮 คอสแบบจับจอยเล่น — สอนสดผ่านการแชร์จอ\n"
            "📘 คู่มือใช้จอย — วิดีโอแนะนำย้อนหลัง\n\n"
            "หากรอการตอบกลับนาน สามารถแท็ก Staff ได้ครับ\n"
            "⏰ เปิดบริการ 24 ชม."
        ),
        color=0x00ffcc
    )

    file = discord.File(BANNER_IMAGE_PATH, filename="banner.png")
    embed.set_image(url="attachment://banner.png")

    await ctx.send(embed=embed, file=file, view=OpenTicketView())

# =====================
# RUN
# =====================

bot.run(TOKEN)
