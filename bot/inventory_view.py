import discord
import time
from database import get_user_ball_instances, ball_exists

class BallsInventoryView(discord.ui.View):
    def __init__(self, bot, user, current_page=0, page_size=15):
        super().__init__(timeout=60)
        self.bot = bot
        self.user = user
        self.current_page = current_page
        self.page_size = page_size
        self.message = None

    async def update_view(self, interaction: discord.Interaction):
        instances, total = get_user_ball_instances(self.user.id, self.current_page, self.page_size)
        embed = self.create_embed(instances, total)
        self.update_buttons(total)
        await interaction.response.edit_message(embed=embed, view=self)

    def create_embed(self, instances, total):
        lines = []
        for bid, bname, caught_at, is_fav in instances:
            fav = "⭐ " if is_fav else ""
            date = caught_at[:10]
            no_str = " (N/O)" if not ball_exists(bname) else ""
            lines.append(f"`#{bid}` {fav}**{bname}**{no_str} — {date}")
            
        embed = discord.Embed(
            title=f"🇺🇦 {self.user.display_name}'s Balls",
            description="\n".join(lines) if lines else "No balls on this page.",
            color=discord.Color.blue()
        )
        total_pages = (total + self.page_size - 1) // self.page_size
        embed.set_footer(text=f"Page {self.current_page + 1} of {max(1, total_pages)} • {total} total balls")
        return embed

    def update_buttons(self, total):
        total_pages = (total + self.page_size - 1) // self.page_size
        self.prev_button.disabled = (self.current_page == 0)
        self.next_button.disabled = (self.current_page >= total_pages - 1)

    @discord.ui.button(label="⬅ Back", style=discord.ButtonStyle.gray)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page -= 1
        await self.update_view(interaction)

    @discord.ui.button(label="Next ⮕", style=discord.ButtonStyle.gray)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page += 1
        await self.update_view(interaction)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("❌ This menu is not for you!", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except:
                pass
