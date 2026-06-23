from __future__ import annotations
import asyncio, random, time, re
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta, timezone
from contextlib import suppress
import discord
from discord.ext import commands
import aiohttp
from core.config import Config, CONFIG, log, Icons, EmbedFactory, fmt_number, fmt_duration, make_bar
from core.database import db
from core.services import ai, cooldowns, cooldown

WYR_QUESTIONS = CONFIG.get("wyr_questions", [["Fight 100 duck-sized horses", "Fight 1 horse-sized duck"]])
TRUTH_QUESTIONS = CONFIG.get("truth_questions", ["What's the most embarrassing thing you've done in public?"])
DARE_CHALLENGES = CONFIG.get("dare_challenges", ["Type your next 5 messages using only your nose."])
NHIE_STATEMENTS = CONFIG.get("nhie_statements", ["Never have I ever lied about my age online."])


class Fun(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="trivia", description="Answer a trivia question")
    async def trivia(self, ctx: commands.Context):
        await ctx.defer()
        questions = [
            ("Which planet is known as the 'Red Planet'?", ["Venus", "Mars", "Jupiter", "Saturn"], 1),
            ("What is the chemical symbol for Gold?", ["Ag", "Fe", "Au", "Pb"], 2),
            ("Who wrote the play 'Hamlet'?", ["Marlowe", "Shakespeare", "Jonson", "Webster"], 1),
            ("What is the capital of Japan?", ["Seoul", "Beijing", "Tokyo", "Bangkok"], 2),
            ("How many continents are on Earth?", ["5", "6", "7", "8"], 2),
            ("What is the largest ocean on Earth?", ["Atlantic", "Indian", "Arctic", "Pacific"], 3),
            ("What is the square root of 64?", ["6", "7", "8", "9"], 2),
            ("Who painted the Mona Lisa?", ["Van Gogh", "Picasso", "Da Vinci", "Rembrandt"], 2),
            ("What is the most spoken language in the world?", ["English", "Spanish", "Mandarin", "Hindi"], 2),
            ("Which element has the atomic number 1?", ["Helium", "Hydrogen", "Oxygen", "Carbon"], 1),
            ("In which year did the Titanic sink?", ["1910", "1912", "1914", "1916"], 1),
            ("What is the currency of the United Kingdom?", ["Euro", "Dollar", "Pound", "Yen"], 2),
            ("Who developed the theory of relativity?", ["Newton", "Einstein", "Hawking", "Galileo"], 1),
            ("What is the capital of Australia?", ["Sydney", "Melbourne", "Canberra", "Perth"], 2),
            ("Which is the longest river in the world?", ["Amazon", "Nile", "Yangtze", "Mississippi"], 1),
            ("What is the hardest natural substance on Earth?", ["Gold", "Iron", "Diamond", "Quartz"], 2),
            ("Which country is known as the Land of the Rising Sun?", ["China", "Korea", "Japan", "Thailand"], 2),
            ("How many bits are in a byte?", ["4", "8", "16", "32"], 1),
            ("What is the largest organ in the human body?", ["Heart", "Lungs", "Liver", "Skin"], 3),
            ("Which gas do plants absorb from the atmosphere?", ["Oxygen", "Carbon Dioxide", "Nitrogen", "Hydrogen"], 1),
            ("What is the capital of Italy?", ["Venice", "Florence", "Rome", "Milan"], 2),
            ("Who was the first person to walk on the Moon?", ["Buzz Aldrin", "Neil Armstrong", "Yuri Gagarin", "John Glenn"], 1),
            ("What is the freezing point of water in Celsius?", ["-32", "0", "32", "100"], 1),
            ("Which animal is known as the 'Ship of the Desert'?", ["Horse", "Elephant", "Camel", "Llama"], 2),
            ("What is the largest desert in the world?", ["Sahara", "Gobi", "Antarctic", "Arabian"], 2),
            ("In what year did World War II end?", ["1943", "1944", "1945", "1946"], 2),
            ("What is the smallest prime number?", ["0", "1", "2", "3"], 2),
            ("Which planet has the most moons?", ["Mars", "Jupiter", "Saturn", "Neptune"], 2),
            ("What is the capital of Canada?", ["Toronto", "Vancouver", "Montreal", "Ottawa"], 3),
            ("Who discovered penicillin?", ["Fleming", "Pasteur", "Curie", "Lister"], 0),
            ("What is the chemical formula for water?", ["CO2", "H2O", "O2", "NaCl"], 1),
            ("Which country is the largest by land area?", ["USA", "China", "Russia", "Canada"], 2),
            ("What is the capital of Egypt?", ["Cairo", "Alexandria", "Luxor", "Giza"], 0),
            ("Which bird is often associated with peace?", ["Eagle", "Hawk", "Dove", "Raven"], 2),
            ("What is the process by which plants make food?", ["Respiration", "Digestion", "Photosynthesis", "Osmosis"], 2),
            ("How many strings does a standard guitar have?", ["4", "5", "6", "7"], 2),
            ("What is the capital of Brazil?", ["Rio", "Sao Paulo", "Brasilia", "Salvador"], 2),
            ("Which continent is the Sahara Desert located on?", ["Asia", "Africa", "South America", "Australia"], 1),
            ("Who wrote the Harry Potter series?", ["Tolkien", "Lewis", "Rowling", "Dahl"], 2),
            ("What is the primary gas in the Sun?", ["Oxygen", "Nitrogen", "Hydrogen", "Helium"], 2),
            ("What is the capital of Russia?", ["St Petersburg", "Moscow", "Kiev", "Minsk"], 1),
        ]

        question, options, correct = random.choice(questions)

        embed = EmbedFactory.info("🧠 Trivia", question)
        for i, opt in enumerate(options):
            embed.add_field(name=f"{chr(65+i)})", value=opt, inline=True)

        embed.set_footer(text="Awaiting technical input: A, B, C, or D")

        msg = await ctx.send(embed=embed)
        if ctx.interaction:
            message = await ctx.interaction.original_response()
        else:
            message = msg

        for emoji in ["🇦", "🇧", "🇨", "🇩"]:
            await message.add_reaction(emoji)

        def check(reaction, user):
            return user.id == ctx.author.id and str(reaction.emoji) in ["🇦", "🇧", "🇨", "🇩"] and reaction.message.id == message.id

        try:
            reaction, user = await self.bot.wait_for("reaction_add", timeout=30.0, check=check)
            index = ["🇦", "🇧", "🇨", "🇩"].index(str(reaction.emoji))

            if index == correct:
                await ctx.send(embed=EmbedFactory.success("Correct!", f"Well done {user.mention}! **{options[correct]}** was the right answer."))
                await db.update_balance(user.id, ctx.guild.id, wallet_delta=100)
            else:
                await ctx.send(embed=EmbedFactory.error("Wrong Answer", f"Sorry {user.mention}, the correct answer was **{options[correct]}**."))
        except asyncio.TimeoutError:
            await ctx.send(embed=EmbedFactory.warning("Time's Up!", f"Nobody answered in time. The correct answer was **{options[correct]}**."))
        finally:
            with suppress(discord.Forbidden):
                await message.clear_reactions()

    @commands.hybrid_command(name="meme", description="Get a random meme")
    async def meme(self, ctx: commands.Context):
        async with aiohttp.ClientSession() as session:
            async with session.get("https://meme-api.com/gimme") as resp:
                data = await resp.json()
                embed = EmbedFactory.base(data['title'], "")
                embed.set_image(url=data['url'])
                embed.set_footer(text=f"r/{data['subreddit']}")
                await ctx.send(embed=embed)

    @commands.hybrid_command(name="fact", description="Get a random interesting fact")
    async def fact(self, ctx: commands.Context):
        async with aiohttp.ClientSession() as session:
            async with session.get("https://uselessfacts.jsph.pl/random.json?language=en") as resp:
                data = await resp.json()
                await ctx.send(embed=EmbedFactory.info("Did you know?", data['text']))

    @commands.hybrid_command(name="8ball", description="Ask the magic 8-ball a question")
    async def eightball(self, ctx: commands.Context, *, question: str):
        responses = CONFIG.get("8ball_responses", [
            "Data indicates: Yes.", "Logic dictates affirmative.", "Calculated probability: Certain.",
            "Outcome likely.", "Sources verify.", "Analysis suggests: Yes.",
            "Probability high.", "System confirms.", "Affirmative.", "Signs point to confirmation.",
            "Data inconclusive, retry.", "Request queued, ask later.", "Confidential data, cannot disclose.",
            "Unable to predict current vector.", "Concentrate and re-run query.",
            "Negative probability.", "Analysis suggests: No.", "Calculated probability: Unlikely.",
            "Outlook negative.", "Data indicates failure."
        ])

        embed = EmbedFactory.info("Magic 8-Ball", f"**Question:** {question}\n**Answer:** {random.choice(responses)}")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="roll", description="Roll dice")
    async def roll(self, ctx: commands.Context, notation: str = "1d6"):
        match = re.match(r"(\d+)d(\d+)", notation.lower())
        if not match:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Format", "Use format like `2d6` or `1d20`"),
                ephemeral=True
            )

        num_dice = int(match.group(1))
        sides = int(match.group(2))

        if num_dice > 20 or sides > 1000:
            return await ctx.send(
                embed=EmbedFactory.error("Too Large", "Max 20 dice, max 1000 sides."),
                ephemeral=True
            )

        rolls = [random.randint(1, sides) for _ in range(num_dice)]
        total = sum(rolls)

        embed = EmbedFactory.info(f"🎲 Rolling {notation}", "")
        embed.add_field(name="Rolls", value=", ".join(map(str, rolls)) if num_dice <= 20 else f"{num_dice} dice rolled", inline=False)
        embed.add_field(name="Total", value=f"**{total}**", inline=True)
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="coinflip", description="Flip a coin")
    async def coinflip(self, ctx: commands.Context, bet: int = 0):
        if bet > 0:
            wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
            if wallet < bet: return await ctx.send("Not enough coins.", ephemeral=True)

        result = random.choice(["Heads", "Tails"])
        if bet > 0:
            win = random.choice([True, False])
            actual_result = result if win else ("Tails" if result == "Heads" else "Heads")
            delta = bet if win else -bet
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=delta)
            msg = f"The coin landed on **{actual_result}**! You {'won' if win else 'lost'} **{fmt_number(bet)}** coins."
        else:
            msg = f"The coin landed on **{result}**."

        await ctx.send(embed=EmbedFactory.info("Coin Flip", msg))

    @commands.hybrid_command(name="wouldyourather", description="Play Would You Rather")
    @cooldown(10)
    async def wouldyourather(self, ctx: commands.Context):
        opt_a, opt_b = random.choice(WYR_QUESTIONS)
        embed = discord.Embed(title="🤔 Would You Rather...", color=Config.COLOR_PRIMARY)
        embed.add_field(name="🅰️ Option A", value=opt_a, inline=True)
        embed.add_field(name="🅱️ Option B", value=opt_b, inline=True)
        embed.set_footer(text="React with 🅰️ or 🅱️ to vote!")
        msg = await ctx.send(embed=embed)
        await msg.add_reaction("🅰️")
        await msg.add_reaction("🅱️")

    @commands.hybrid_command(name="truth", description="Get a truth question to answer")
    @cooldown(10)
    async def truth(self, ctx: commands.Context):
        question = random.choice(TRUTH_QUESTIONS)
        embed = discord.Embed(title="😳 Truth!", description=question, color=0xFF6B9D)
        embed.set_footer(text=f"Question for {ctx.author.display_name} — be honest!")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="dare", description="Get a dare challenge")
    @cooldown(10)
    async def dare(self, ctx: commands.Context):
        challenge = random.choice(DARE_CHALLENGES)
        embed = discord.Embed(title="😈 Dare!", description=challenge, color=0xFF4500)
        embed.set_footer(text=f"Dare for {ctx.author.display_name} — no backing out!")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="neverhaveiever", description="Play Never Have I Ever")
    @cooldown(10)
    async def neverhaveiever(self, ctx: commands.Context):
        statement = random.choice(NHIE_STATEMENTS)
        embed = discord.Embed(title="🤚 Never Have I Ever...", description=f"**{statement}**", color=0x9B59B6)
        embed.set_footer(text="React with ✅ if you HAVE, ❌ if you haven't!")
        msg = await ctx.send(embed=embed)
        await msg.add_reaction("✅")
        await msg.add_reaction("❌")

    @commands.hybrid_command(name="lore", description="Generate server lore using AI")
    async def lore(self, ctx: commands.Context):
        await ctx.defer()
        users = [m.display_name for m in ctx.guild.members if m.status != discord.Status.offline][:5]
        channels = [c.name for c in ctx.guild.text_channels[:5]]

        story = await ai.generate_lore(ctx.guild.name, users, channels)
        await ctx.send(embed=EmbedFactory.info(f"Server Lore: {ctx.guild.name}", story))

    @commands.hybrid_command(name="guess", description="Guess the number (1-100)")
    async def guess(self, ctx: commands.Context):
        number = random.randint(1, 100)
        embed = EmbedFactory.info("🔢 Number Guess", f"I'm thinking of a number between 1 and 100!\nType your guess in chat.")
        await ctx.send(embed=embed)

        def check(m):
            return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id and m.content.isdigit()

        attempts = 0
        while attempts < 7:
            try:
                msg = await self.bot.wait_for("message", check=check, timeout=60.0)
                attempts += 1
                guess_num = int(msg.content)

                if guess_num == number:
                    await ctx.send(
                        embed=EmbedFactory.success("🎉 Correct!", f"The number was **{number}**! You got it in {attempts} attempts.")
                    )
                    return
                elif guess_num < number:
                    await ctx.send(f"Vector: Higher (Iteration: {attempts}/7)")
                else:
                    await ctx.send(f"Vector: Lower (Iteration: {attempts}/7)")
            except asyncio.TimeoutError:
                await ctx.send(
                    embed=EmbedFactory.error("⏰ Timeout", f"The number was **{number}**")
                )
                return

        await ctx.send(
            embed=EmbedFactory.error("Game Over", f"The number was **{number}**")
        )

    @commands.hybrid_command(name="calculate", description="Evaluate a mathematical expression")
    async def calculate(self, ctx: commands.Context, *, expression: str):
        await ctx.defer()

        allowed_chars = "0123456789+-*/(). "
        if not all(c in allowed_chars for c in expression):
            return await ctx.send(embed=EmbedFactory.error("Invalid Expression", "Only numbers and basic operators (+-*/()) are allowed."), ephemeral=True)

        try:
            result = eval(expression)
            embed = EmbedFactory.info("🧮 Calculator", f"**Expression:** `{expression}`\n**Result:** `{result}`")
            await ctx.send(embed=embed)
        except (SyntaxError, TypeError, NameError, ZeroDivisionError) as e:
            embed = EmbedFactory.error("Calculation Error", f"Invalid expression or calculation error: `{e}`")
            await ctx.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Fun(bot))
