from __future__ import annotations
import random, time, asyncio
from typing import Optional, Any, Dict, List, Tuple
from datetime import timedelta
import discord
from discord import app_commands
from discord.ext import commands
from core.config import Config, CONFIG, log, Icons, EmbedFactory, fmt_number, fmt_duration
from core.database import db
from core.services import cooldowns, cooldown

SHOP_ITEMS = CONFIG.get("shop_items", {})


class HeistJoinView(discord.ui.View):
    def __init__(self, heist_data: dict):
        super().__init__(timeout=60)
        self.heist_data = heist_data

    @discord.ui.button(label="Join Heist", style=discord.ButtonStyle.danger, emoji="🔫")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = interaction.user.id
        if uid in self.heist_data["participants"]:
            return await interaction.response.send_message("You're already in!", ephemeral=True)
        wallet, _ = await db.get_balance(uid, interaction.guild_id)
        entry = self.heist_data["entry"]
        if wallet < entry:
            return await interaction.response.send_message(
                f"You need at least **{fmt_number(entry)}** coins to join.", ephemeral=True)
        await db.update_balance(uid, interaction.guild_id, wallet_delta=-entry)
        self.heist_data["participants"].append(uid)
        self.heist_data["pot"] += entry
        await interaction.response.send_message(
            f"✅ You joined the heist! Pot is now **{fmt_number(self.heist_data['pot'])}** coins.", ephemeral=True)


class TradeView(discord.ui.View):
    def __init__(self, sender: discord.Member, receiver: discord.Member, sender_offer: int, receiver_offer: int):
        super().__init__(timeout=60)
        self.sender = sender
        self.receiver = receiver
        self.sender_offer = sender_offer
        self.receiver_offer = receiver_offer
        self.resolved = False

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.success, emoji="✅")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.receiver.id:
            return await interaction.response.send_message("This trade isn't for you.", ephemeral=True)
        if self.resolved:
            return
        self.resolved = True
        self.stop()

        r_wallet, _ = await db.get_balance(self.receiver.id, interaction.guild_id)
        s_wallet, _ = await db.get_balance(self.sender.id, interaction.guild_id)

        if r_wallet < self.receiver_offer:
            return await interaction.response.send_message(
                embed=EmbedFactory.error("Trade Failed", f"{self.receiver.mention} doesn't have enough coins."))
        if s_wallet < self.sender_offer:
            return await interaction.response.send_message(
                embed=EmbedFactory.error("Trade Failed", f"{self.sender.mention} no longer has enough coins."))

        await db.update_balance(self.sender.id, interaction.guild_id,
                                wallet_delta=-self.sender_offer + self.receiver_offer)
        await db.update_balance(self.receiver.id, interaction.guild_id,
                                wallet_delta=-self.receiver_offer + self.sender_offer)

        await interaction.response.edit_message(
            embed=discord.Embed(
                title="🤝 Trade Completed!",
                description=(
                    f"{self.sender.mention} gave **{fmt_number(self.sender_offer)}** coins\n"
                    f"{self.receiver.mention} gave **{fmt_number(self.receiver_offer)}** coins"
                ),
                color=Config.COLOR_SUCCESS
            ),
            view=None
        )

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.danger, emoji="❌")
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id not in (self.receiver.id, self.sender.id):
            return await interaction.response.send_message("This isn't your trade.", ephemeral=True)
        self.resolved = True
        self.stop()
        await interaction.response.edit_message(
            embed=EmbedFactory.error("Trade Declined", "The trade was declined."), view=None)


class AuctionBidModal(discord.ui.Modal, title="Place a Bid"):
    amount = discord.ui.TextInput(label="Your Bid Amount", placeholder="Enter coins", min_length=1, max_length=12)

    def __init__(self, auction_row):
        super().__init__()
        self.auction_row = auction_row

    async def on_submit(self, interaction: discord.Interaction):
        try:
            bid = int(self.amount.value)
        except ValueError:
            return await interaction.response.send_message("Invalid amount.", ephemeral=True)

        if bid <= self.auction_row["current_bid"]:
            return await interaction.response.send_message(
                f"Your bid must be higher than the current bid of **{fmt_number(self.auction_row['current_bid'])}**.", ephemeral=True)

        wallet, _ = await db.get_balance(interaction.user.id, interaction.guild_id)
        if wallet < bid:
            return await interaction.response.send_message(f"You only have {fmt_number(wallet)} coins.", ephemeral=True)

        if self.auction_row["bidder_id"]:
            await db.update_balance(self.auction_row["bidder_id"], interaction.guild_id, wallet_delta=self.auction_row["current_bid"])

        await db.update_balance(interaction.user.id, interaction.guild_id, wallet_delta=-bid)
        await db.execute(
            "UPDATE auctions SET current_bid = ?, bidder_id = ? WHERE id = ?",
            (bid, interaction.user.id, self.auction_row["id"])
        )
        await interaction.response.send_message(
            embed=EmbedFactory.success("Bid Placed!", f"You bid **{fmt_number(bid)}** coins on **{self.auction_row['item_name']}**!"),
            ephemeral=True
        )


class AuctionView(discord.ui.View):
    def __init__(self, auction_row):
        super().__init__(timeout=None)
        self.auction_row = auction_row

    @discord.ui.button(label="Place Bid", style=discord.ButtonStyle.primary, emoji="💰")
    async def bid(self, interaction: discord.Interaction, button: discord.ui.Button):
        row = await db.fetch_one("SELECT * FROM auctions WHERE id = ?", (self.auction_row["id"],))
        if not row or row["status"] != "active":
            return await interaction.response.send_message("This auction has ended.", ephemeral=True)
        if time.time() > row["ends_at"]:
            return await interaction.response.send_message("This auction has already ended.", ephemeral=True)
        self.auction_row = row
        await interaction.response.send_modal(AuctionBidModal(row))


class Economy(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="balance", description="Check your balance")
    @app_commands.describe(user="The user to check (defaults to yourself)")
    async def balance(self, ctx: commands.Context, user: discord.Member = None):
        user = user or ctx.author
        await ctx.defer()
        wallet, bank = await db.get_balance(user.id, ctx.guild.id)

        embed = EmbedFactory.base(f"Financial Summary: {user.display_name}", "", Config.COLOR_PRIMARY)
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.add_field(name="Wallet", value=f"**{fmt_number(wallet)}** coins", inline=True)
        embed.add_field(name="Bank", value=f"**{fmt_number(bank)}** coins", inline=True)
        embed.add_field(name="Net Worth", value=f"**{fmt_number(wallet + bank)}** coins", inline=True)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="daily", description="Claim your daily reward")
    async def daily(self, ctx: commands.Context):
        await ctx.defer()
        if not await db.can_daily(ctx.author.id, ctx.guild.id):
            return await ctx.send(
                embed=EmbedFactory.warning("Access Denied", "Daily allocation already distributed. Retry in 24h."),
            )

        amount = await db.claim_daily(ctx.author.id, ctx.guild.id)

        embed = EmbedFactory.success(
            "Allocation Distributed",
            f"Received: **{fmt_number(amount)}** credits"
        )
        embed.set_thumbnail(url=ctx.author.display_avatar.url)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="work", description="Work for coins")
    async def work(self, ctx: commands.Context):
        cd = cooldowns.is_on_cooldown(ctx.author.id, "work", 3600)
        if cd is not None:
            return await ctx.send(
                embed=EmbedFactory.warning("Cooldown", f"Work again in **{cd/3600:.1f}** hours"),
                ephemeral=True
            )

        await ctx.defer()
        jobs = CONFIG.get("work_jobs", [
            {"name": "Programmer", "min_pay": 200, "max_pay": 500},
            {"name": "Artist", "min_pay": 150, "max_pay": 400},
            {"name": "Chef", "min_pay": 100, "max_pay": 350},
            {"name": "Driver", "min_pay": 80, "max_pay": 300},
            {"name": "Teacher", "min_pay": 180, "max_pay": 450},
            {"name": "Mechanic", "min_pay": 120, "max_pay": 380},
        ])
        chosen = random.choice(jobs)
        job, min_pay, max_pay = chosen["name"], chosen["min_pay"], chosen["max_pay"]
        amount = random.randint(min_pay, max_pay)

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=amount)

        embed = EmbedFactory.success(
            "Employment Credit",
            f"Role: {job}\nCompensation: **{fmt_number(amount)}** credits"
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="give", description="Transfer coins to another user")
    @app_commands.describe(user="The user to give coins to", amount="Amount to transfer")
    async def give(self, ctx: commands.Context, user: discord.Member, amount: int):
        if user.bot or user.id == ctx.author.id:
            return await ctx.send(embed=EmbedFactory.error("Invalid User", "You can't give money to bots or yourself."), ephemeral=True)

        if amount <= 0:
            return await ctx.send(embed=EmbedFactory.error("Invalid Amount", "Transfer amount must be positive."), ephemeral=True)

        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
        if wallet < amount:
            return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", "You don't have enough coins in your wallet."), ephemeral=True)

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-amount)
        await db.update_balance(user.id, ctx.guild.id, wallet_delta=amount)

        await ctx.send(embed=EmbedFactory.success("Transfer Successful", f"Sent **{fmt_number(amount)}** coins to {user.mention}."))

    @commands.hybrid_command(name="richest", description="Richest users leaderboard")
    async def richest(self, ctx: commands.Context):
        top = await db.get_wealth_leaderboard(ctx.guild.id)
        if not top:
            return await ctx.send("No data found.")

        description = []
        for i, row in enumerate(top, 1):
            user = ctx.guild.get_member(row["user_id"]) or await self.bot.fetch_user(row["user_id"])
            description.append(f"`{i}.` {user.mention} — **{fmt_number(row['total'])}** coins")

        embed = EmbedFactory.base("Wealth Concentration", "\n".join(description), Config.COLOR_PRIMARY)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="deposit", description="Deposit coins to your bank")
    @app_commands.describe(amount="Amount to deposit (or 'all')")
    async def deposit(self, ctx: commands.Context, amount: str):
        await ctx.defer()
        wallet, bank = await db.get_balance(ctx.author.id, ctx.guild.id)

        if amount.lower() == "all":
            amount = wallet
        else:
            try:
                amount = int(amount.replace(",", ""))
            except ValueError:
                return await ctx.send(
                    embed=EmbedFactory.error("Invalid Amount", "Enter a number or 'all'"),
                )

        if amount <= 0 or amount > wallet:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Amount", "Not enough coins in wallet."),
            )

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-amount, bank_delta=amount)

        embed = EmbedFactory.success(
            "Transaction Successful",
            f"Transferred **{fmt_number(amount)}** credits to secure vault."
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="withdraw", description="Withdraw coins from your bank")
    @app_commands.describe(amount="Amount to withdraw (or 'all')")
    async def withdraw(self, ctx: commands.Context, amount: str):
        await ctx.defer()
        wallet, bank = await db.get_balance(ctx.author.id, ctx.guild.id)

        if amount.lower() == "all":
            amount = bank
        else:
            try:
                amount = int(amount.replace(",", ""))
            except ValueError:
                return await ctx.send(
                    embed=EmbedFactory.error("Invalid Amount", "Enter a number or 'all'"),
                )

        if amount <= 0 or amount > bank:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Amount", "Not enough coins in bank."),
            )

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=amount, bank_delta=-amount)

        embed = EmbedFactory.success(
            "Vault Access Granted",
            f"Retrieved **{fmt_number(amount)}** credits from storage."
        )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="gamble", description="Gamble your coins")
    @app_commands.describe(amount="Amount to gamble")
    async def gamble(self, ctx: commands.Context, amount: int):
        await ctx.defer()
        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)

        if amount <= 0 or amount > wallet:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Amount", "You don't have enough coins."),
            )

        if random.random() < 0.45:
            inv = await db.get_inventory(ctx.author.id, ctx.guild.id)
            winnings = amount
            if inv.get("lucky_charm", 0) > 0 and random.random() < 0.05:
                winnings = amount * 2  # Lucky charm doubles winnings on proc
                await db.update_inventory(ctx.author.id, ctx.guild.id, inv)
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=winnings)
            embed = EmbedFactory.success(
                "Probability Outcome: Win",
                f"Yield: **{fmt_number(winnings)}** credits\nBalance: **{fmt_number(wallet + winnings)}**"
            )
        else:
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-amount)
            embed = EmbedFactory.error(
                "Probability Outcome: Loss",
                f"Deficit: **{fmt_number(amount)}** credits\nBalance: **{fmt_number(wallet - amount)}**"
            )

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="rob", description="Try to rob another user")
    @app_commands.describe(user="The user to rob")
    @commands.cooldown(1, 1800, commands.BucketType.user)
    async def rob(self, ctx: commands.Context, user: discord.Member):
        if user.bot or user.id == ctx.author.id:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Target", "You can't rob bots or yourself!"),
                ephemeral=True
            )

        await ctx.defer()
        target_wallet, _ = await db.get_balance(user.id, ctx.guild.id)

        if target_wallet < 100:
            return await ctx.send(
                embed=EmbedFactory.error("Too Poor", f"{user.mention} doesn't have enough coins to rob."),
                ephemeral=True
            )

        target_inv = await db.get_inventory(user.id, ctx.guild.id)
        if target_inv.get("rob_shield", 0) > 0:
            target_inv["rob_shield"] -= 1
            await db.update_inventory(user.id, ctx.guild.id, target_inv)
            return await ctx.send(embed=EmbedFactory.warning(
                "Robbery Foiled!",
                f"{user.mention} used a Rob Shield and blocked your attempt!"
            ))

        if random.random() < 0.4:
            amount = random.randint(50, min(500, target_wallet // 2))
            await db.update_balance(user.id, ctx.guild.id, wallet_delta=-amount)
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=amount)
            embed = EmbedFactory.success(
                "Infiltration Successful",
                f"Extracted **{fmt_number(amount)}** credits from {user.mention}."
            )
        else:
            fine = random.randint(50, 200)
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-fine)
            embed = EmbedFactory.error(
                "Security Alert",
                f"Apprehended. Penalty: **{fmt_number(fine)}** credits."
            )

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="shop", description="View the item shop")
    async def shop(self, ctx: commands.Context):
        embed = EmbedFactory.base("Resource Exchange", "Specify Item ID for acquisition.", Config.COLOR_PRIMARY)
        for item_id, item in SHOP_ITEMS.items():
            embed.add_field(
                name=f"{item['name']} (ID: {item_id})",
                value=f"Cost: **{fmt_number(item['price'])}** • {item.get('description', item.get('desc', ''))}",
                inline=False
            )
        embed.set_footer(text="Format: /buy <item_id>")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="buy", description="Buy an item from the shop")
    @app_commands.describe(item_id="The ID of the item (e.g., xp_boost)")
    async def buy(self, ctx: commands.Context, item_id: str):
        if item_id not in SHOP_ITEMS:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Item", "Use `/shop` to see available items."),
                ephemeral=True
            )

        item = SHOP_ITEMS[item_id]
        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)

        if wallet < item["price"]:
            return await ctx.send(
                embed=EmbedFactory.error("Insufficient Funds", f"You need {fmt_number(item['price'])} coins."),
                ephemeral=True
            )

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-item["price"])
        inventory = await db.get_inventory(ctx.author.id, ctx.guild.id)

        if item_id == "xp_boost":
            inventory["multiplier"] = 1.5
            await db.execute(
                "UPDATE users SET multiplier = 1.5 WHERE user_id = ? AND guild_id = ?",
                (ctx.author.id, ctx.guild.id)
            )
        elif item_id == "rob_shield":
            inventory["rob_shield"] = inventory.get("rob_shield", 0) + 1
        elif item_id == "daily_boost":
            inventory["daily_boost"] = inventory.get("daily_boost", 0) + 1

        await db.update_inventory(ctx.author.id, ctx.guild.id, inventory)

        if item_id == "xp_potion":
            await db.add_xp(ctx.author.id, ctx.guild.id, 500)
            return await ctx.send(embed=EmbedFactory.success(
                "XP Potion Used!", "You gained 500 XP!"
            ))

        await ctx.send(embed=EmbedFactory.success(
            "Purchase Successful!",
            f"You bought **{item['name']}** for {fmt_number(item['price'])} coins."
        ))

    @commands.hybrid_command(name="crime", description="Commit a crime for high rewards/risk")
    @cooldown(3600)
    async def crime(self, ctx: commands.Context):
        await ctx.defer()
        success = random.random() > 0.65
        if success:
            gain = random.randint(1000, 5000)
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=gain)
            await ctx.send(embed=EmbedFactory.success("Crime Successful", f"You pulled off a heist and got **{fmt_number(gain)}** coins!"))
        else:
            fine = random.randint(500, 2000)
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-fine)
            await ctx.send(embed=EmbedFactory.error("Caught!", f"The authorities caught you. You were fined **{fmt_number(fine)}** coins."))

    @commands.hybrid_command(name="heist", description="Start a server-wide heist event")
    @cooldown(300)
    @app_commands.describe(entry="Entry fee per participant (default 500)")
    async def heist(self, ctx: commands.Context, entry: int = 500):
        await ctx.defer()
        if entry < 100:
            return await ctx.send(embed=EmbedFactory.error("Invalid Entry", "Minimum entry is 100 coins."), ephemeral=True)

        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
        if wallet < entry:
            return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", f"You need {fmt_number(entry)} coins to start a heist."), ephemeral=True)

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-entry)
        heist_data = {
            "host": ctx.author.id,
            "participants": [ctx.author.id],
            "entry": entry,
            "pot": entry,
            "guild_id": ctx.guild.id,
        }

        view = HeistJoinView(heist_data)
        embed = discord.Embed(
            title="SERVER HEIST — RECRUITING",
            description=f"**{ctx.author.mention}** is planning a heist!\n\nEntry fee: **{fmt_number(entry)}** coins\nHeist launches in **60 seconds** — click to join!",
            color=Config.COLOR_DANGER
        )
        embed.set_footer(text="All participants split the pot if successful!")
        msg = await ctx.send(embed=embed, view=view)
        await asyncio.sleep(60)
        view.stop()

        participants = heist_data["participants"]
        pot = heist_data["pot"]

        if len(participants) < 2:
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=entry)
            return await ctx.channel.send(embed=EmbedFactory.warning("Heist Cancelled", "Not enough crew members. Entry fee refunded."))

        success_chance = min(0.3 + len(participants) * 0.1, 0.8)
        if random.random() < success_chance:
            cut = pot // len(participants)
            for uid in participants:
                await db.update_balance(uid, ctx.guild.id, wallet_delta=cut)
            mentions = " ".join([f"<@{uid}>" for uid in participants])
            await ctx.channel.send(embed=discord.Embed(
                title="HEIST SUCCESSFUL!",
                description=f"The crew pulled it off!\n\n{mentions}\n\nEach member receives **{fmt_number(cut)}** coins!",
                color=Config.COLOR_SUCCESS
            ))
        else:
            await ctx.channel.send(embed=discord.Embed(
                title="HEIST FAILED!",
                description=f"The crew was caught by authorities! All **{fmt_number(pot)}** coins seized.\n\nBetter luck next time.",
                color=Config.COLOR_DANGER
            ))

    @commands.hybrid_command(name="trade", description="Offer a coin trade with another user")
    @app_commands.describe(user="Who to trade with", your_offer="Coins you offer", their_offer="Coins you want from them")
    async def trade(self, ctx: commands.Context, user: discord.Member, your_offer: int, their_offer: int):
        if user.bot or user.id == ctx.author.id:
            return await ctx.send(embed=EmbedFactory.error("Invalid Target", "You can't trade with bots or yourself."), ephemeral=True)
        if your_offer < 0 or their_offer < 0:
            return await ctx.send(embed=EmbedFactory.error("Invalid Amount", "Amounts must be positive."), ephemeral=True)

        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
        if wallet < your_offer:
            return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", f"You only have {fmt_number(wallet)} coins."), ephemeral=True)

        view = TradeView(ctx.author, user, your_offer, their_offer)
        embed = discord.Embed(title="Trade Offer", color=Config.COLOR_INFO)
        embed.add_field(name=f"{ctx.author.display_name} offers", value=f"**{fmt_number(your_offer)}** coins", inline=True)
        embed.add_field(name=f"{user.display_name} must give", value=f"**{fmt_number(their_offer)}** coins", inline=True)
        embed.set_footer(text=f"{user.display_name}, accept or decline within 60 seconds.")
        await ctx.send(content=user.mention, embed=embed, view=view)

    @commands.hybrid_command(name="market", description="Browse or list items on the global market")
    @app_commands.describe(action="list/browse/buy", item_name="Item name (for listing)", price="Price (for listing)", listing_id="ID to buy (for buying)")
    async def market(self, ctx: commands.Context, action: str = "browse", item_name: str = None, price: int = None, listing_id: int = None):
        await ctx.defer()
        action = action.lower()

        if action == "browse":
            rows = await db.fetch_all(
                "SELECT * FROM market WHERE 1=1 ORDER BY created_at DESC LIMIT 15"
            )
            if not rows:
                return await ctx.send(embed=EmbedFactory.info("Market", "The market is empty. List items with `/market list <item> <price>`."))
            embed = discord.Embed(title="Global Market", color=Config.COLOR_PRIMARY)
            for row in rows:
                embed.add_field(
                    name=f"[#{row['id']}] {row['item_id']}",
                    value=f"Seller: <@{row['seller_id']}>\nPrice: **{fmt_number(row['price'])}** coins",
                    inline=True
                )
            embed.set_footer(text="Buy with: /market buy <listing_id>")
            await ctx.send(embed=embed)

        elif action == "list":
            if not item_name or not price:
                return await ctx.send(embed=EmbedFactory.error("Usage", "`/market list <item_name> <price>`"), ephemeral=True)
            if price < 1:
                return await ctx.send(embed=EmbedFactory.error("Invalid Price", "Price must be at least 1."), ephemeral=True)

            inv = await db.get_inventory(ctx.author.id, ctx.guild.id)
            item_key = item_name.lower().replace(" ", "_")
            if inv.get(item_key, 0) < 1:
                return await ctx.send(embed=EmbedFactory.error("Not in Inventory", f"You don't own `{item_name}`."), ephemeral=True)

            inv[item_key] -= 1
            if inv[item_key] == 0: del inv[item_key]
            await db.update_inventory(ctx.author.id, ctx.guild.id, inv)
            await db.execute(
                "INSERT INTO market (seller_id, item_id, price) VALUES (?, ?, ?)",
                (ctx.author.id, item_name, price)
            )
            await ctx.send(embed=EmbedFactory.success("Listed!", f"**{item_name}** listed for **{fmt_number(price)}** coins."))

        elif action == "buy":
            if not listing_id:
                return await ctx.send(embed=EmbedFactory.error("Usage", "`/market buy <listing_id>`"), ephemeral=True)
            row = await db.fetch_one("SELECT * FROM market WHERE id = ?", (listing_id,))
            if not row:
                return await ctx.send(embed=EmbedFactory.error("Not Found", "That listing doesn't exist."), ephemeral=True)
            if row["seller_id"] == ctx.author.id:
                return await ctx.send(embed=EmbedFactory.error("Can't Buy", "You can't buy your own listing."), ephemeral=True)

            wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
            if wallet < row["price"]:
                return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", f"You need {fmt_number(row['price'])} coins."), ephemeral=True)

            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=-row["price"])
            await db.update_balance(row["seller_id"], ctx.guild.id, wallet_delta=row["price"])
            inv = await db.get_inventory(ctx.author.id, ctx.guild.id)
            item_key = row["item_id"].lower().replace(" ", "_")
            inv[item_key] = inv.get(item_key, 0) + 1
            await db.update_inventory(ctx.author.id, ctx.guild.id, inv)
            await db.execute("DELETE FROM market WHERE id = ?", (listing_id,))
            await ctx.send(embed=EmbedFactory.success("Purchased!", f"You bought **{row['item_id']}** for **{fmt_number(row['price'])}** coins!"))
        else:
            await ctx.send(embed=EmbedFactory.error("Invalid Action", "Use `browse`, `list`, or `buy`."), ephemeral=True)

    @commands.hybrid_command(name="auction", description="Start an auction or view active ones")
    @app_commands.describe(action="start/list", item_name="Item to auction (for start)", starting_price="Starting bid (for start)", duration="Duration in minutes (default 10)")
    async def auction(self, ctx: commands.Context, action: str = "list", item_name: str = None, starting_price: int = None, duration: int = 10):
        await ctx.defer()
        action = action.lower()

        if action == "list":
            rows = await db.fetch_all(
                "SELECT * FROM auctions WHERE guild_id = ? AND status = 'active' ORDER BY ends_at ASC LIMIT 5",
                (ctx.guild.id,)
            )
            if not rows:
                return await ctx.send(embed=EmbedFactory.info("Auctions", "No active auctions. Start one with `/auction start <item> <price>`."))
            embed = discord.Embed(title="Active Auctions", color=Config.COLOR_PRIMARY)
            for row in rows:
                ends_ts = int(row["ends_at"])
                bidder_str = f"<@{row['bidder_id']}>" if row["bidder_id"] else "No bids yet"
                embed.add_field(
                    name=f"[#{row['id']}] {row['item_name']}",
                    value=f"Current Bid: **{fmt_number(row['current_bid'])}**\nTop Bidder: {bidder_str}\nEnds: <t:{ends_ts}:R>",
                    inline=True
                )
            await ctx.send(embed=embed)

        elif action == "start":
            if not item_name or not starting_price:
                return await ctx.send(embed=EmbedFactory.error("Usage", "`/auction start <item_name> <starting_price>`"), ephemeral=True)
            if starting_price < 1:
                return await ctx.send(embed=EmbedFactory.error("Invalid Price", "Starting price must be at least 1."), ephemeral=True)
            if duration < 1 or duration > 1440:
                return await ctx.send(embed=EmbedFactory.error("Invalid Duration", "Duration must be 1-1440 minutes."), ephemeral=True)

            inv = await db.get_inventory(ctx.author.id, ctx.guild.id)
            item_key = item_name.lower().replace(" ", "_")
            if inv.get(item_key, 0) < 1:
                return await ctx.send(embed=EmbedFactory.error("Not in Inventory", f"You don't own `{item_name}`."), ephemeral=True)

            inv[item_key] -= 1
            if inv[item_key] == 0: del inv[item_key]
            await db.update_inventory(ctx.author.id, ctx.guild.id, inv)

            ends_at = time.time() + duration * 60
            await db.execute(
                "INSERT INTO auctions (guild_id, seller_id, item_name, starting_price, current_bid, ends_at) VALUES (?, ?, ?, ?, ?, ?)",
                (ctx.guild.id, ctx.author.id, item_name, starting_price, starting_price, ends_at)
            )
            row = await db.fetch_one(
                "SELECT * FROM auctions WHERE guild_id = ? AND seller_id = ? ORDER BY id DESC LIMIT 1",
                (ctx.guild.id, ctx.author.id)
            )
            view = AuctionView(row)
            embed = discord.Embed(
                title=f"Auction Started — {item_name}",
                description=f"Seller: {ctx.author.mention}\nStarting Bid: **{fmt_number(starting_price)}**\nEnds: <t:{int(ends_at)}:R>",
                color=Config.COLOR_PRIMARY
            )
            await ctx.send(embed=embed, view=view)

            await asyncio.sleep(duration * 60)
            final = await db.fetch_one("SELECT * FROM auctions WHERE id = ?", (row["id"],))
            if not final or final["status"] != "active":
                return
            await db.execute("UPDATE auctions SET status = 'ended' WHERE id = ?", (row["id"],))
            if final["bidder_id"]:
                inv2 = await db.get_inventory(final["bidder_id"], ctx.guild.id)
                inv2[item_key] = inv2.get(item_key, 0) + 1
                await db.update_inventory(final["bidder_id"], ctx.guild.id, inv2)
                await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=final["current_bid"])
                await ctx.channel.send(embed=discord.Embed(
                    title="Auction Ended!",
                    description=f"**{item_name}** sold to <@{final['bidder_id']}> for **{fmt_number(final['current_bid'])}** coins!",
                    color=Config.COLOR_SUCCESS
                ))
            else:
                inv2 = await db.get_inventory(ctx.author.id, ctx.guild.id)
                inv2[item_key] = inv2.get(item_key, 0) + 1
                await db.update_inventory(ctx.author.id, ctx.guild.id, inv2)
                await ctx.channel.send(embed=EmbedFactory.warning("Auction Ended", f"**{item_name}** received no bids and was returned to {ctx.author.mention}."))
        else:
            await ctx.send(embed=EmbedFactory.error("Invalid Action", "Use `list` or `start`."), ephemeral=True)

    @commands.hybrid_command(name="addcoins", description="Give coins to a user (Admin only)")
    @commands.has_permissions(administrator=True)
    @app_commands.describe(user="The user to receive coins", amount="Amount of coins to add")
    async def addcoins(self, ctx: commands.Context, user: discord.Member, amount: int):
        if amount <= 0:
            return await ctx.send(embed=EmbedFactory.error("Invalid Amount", "Please provide a positive integer."), ephemeral=True)

        await db.update_balance(user.id, ctx.guild.id, wallet_delta=amount)
        wallet, bank = await db.get_balance(user.id, ctx.guild.id)

        embed = EmbedFactory.success(
            "Coins Added Successfully",
            f"Successfully transferred **{fmt_number(amount)}** coins to {user.mention}'s wallet."
        )
        embed.add_field(name="Wallet Balance", value=f"**{fmt_number(wallet)}** coins", inline=True)
        embed.add_field(name="Bank Balance", value=f"**{fmt_number(bank)}** coins", inline=True)
        embed.add_field(name="Net Worth", value=f"**{fmt_number(wallet + bank)}** coins", inline=True)
        embed.set_thumbnail(url=user.display_avatar.url)

        await ctx.send(embed=embed)

    @commands.hybrid_command(name="removecoins", description="Take coins from a user (Admin only)")
    @commands.has_permissions(administrator=True)
    @app_commands.describe(user="The user to remove coins from", amount="Amount of coins to remove")
    async def removecoins(self, ctx: commands.Context, user: discord.Member, amount: int):
        if amount <= 0:
            return await ctx.send(embed=EmbedFactory.error("Invalid Amount", "Please provide a positive integer."), ephemeral=True)

        await db.update_balance(user.id, ctx.guild.id, wallet_delta=-amount)
        wallet, bank = await db.get_balance(user.id, ctx.guild.id)

        embed = EmbedFactory.success(
            "Coins Removed Successfully",
            f"Successfully removed **{fmt_number(amount)}** coins from {user.mention}'s wallet."
        )
        embed.add_field(name="Wallet Balance", value=f"**{fmt_number(wallet)}** coins", inline=True)
        embed.add_field(name="Bank Balance", value=f"**{fmt_number(bank)}** coins", inline=True)
        embed.add_field(name="Net Worth", value=f"**{fmt_number(wallet + bank)}** coins", inline=True)
        embed.set_thumbnail(url=user.display_avatar.url)

        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Economy(bot))
