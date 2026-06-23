"""
Cog — All game commands and game UI views.
"""

from __future__ import annotations

import asyncio
import random
import time
import re
from typing import Any, Dict, List, Optional, Tuple
from datetime import timedelta
from contextlib import suppress
from io import BytesIO

import discord
from discord.ext import commands

from core.config import Config, CONFIG, log, Icons, EmbedFactory, fmt_number, fmt_duration, make_bar
from core.database import db
from core.services import cooldowns, cooldown
from cogs.events import (
    _connect4_games,
    _wordchain_games,
    _mafia_games,
    _uno_games,
)


# ─── HANGMAN ─────────────────────────────────────────────────


class HangmanGame:
    def __init__(self, word: str):
        self.word = word.lower()
        self.guessed_letters = set()
        self.display_guesses = set()
        self.incorrect_guesses = 0
        self.max_incorrect_guesses = 6

    def display_word(self) -> str:
        return " ".join([c if c in self.guessed_letters else "_" for c in self.word])

    def guess(self, letter: str) -> bool:
        letter = letter.lower()
        if letter in self.guessed_letters:
            return False
        self.display_guesses.add(letter)
        self.guessed_letters.add(letter)
        if letter in self.word:
            return True
        else:
            self.incorrect_guesses += 1
            return False

    def is_won(self) -> bool:
        return all(c in self.guessed_letters for c in self.word)

    def is_lost(self) -> bool:
        return self.incorrect_guesses >= self.max_incorrect_guesses


# ─── TIC TAC TOE ─────────────────────────────────────────────


class TicTacToeButton(discord.ui.Button['TicTacToeView']):
    def __init__(self, x: int, y: int):
        super().__init__(style=discord.ButtonStyle.secondary, label='\u200b', row=y)
        self.x = x
        self.y = y

    async def callback(self, interaction: discord.Interaction):
        view = self.view
        if interaction.user.id != view.current_player.id:
            return await interaction.response.send_message("It's not your turn!", ephemeral=True)

        content = "❌" if view.turn == 'X' else "⭕"
        self.label = content
        self.style = discord.ButtonStyle.danger if view.turn == 'X' else discord.ButtonStyle.success
        self.disabled = True

        view.board[self.y][self.x] = view.turn

        if view.check_win():
            for child in view.children:
                child.disabled = True
            await interaction.response.edit_message(content=f"🎉 {view.current_player.mention} Wins!", view=view)
            view.stop()
            return

        if view.check_tie():
            await interaction.response.edit_message(content="🤝 It's a tie!", view=view)
            view.stop()
            return

        view.turn = 'O' if view.turn == 'X' else 'X'
        view.current_player = view.p2 if view.turn == 'O' else view.p1
        await interaction.response.edit_message(content=f"It's {view.current_player.mention}'s turn!", view=view)


class TicTacToeView(discord.ui.View):
    def __init__(self, p1, p2):
        super().__init__(timeout=60)
        self.p1 = p1
        self.p2 = p2
        self.turn = 'X'
        self.current_player = p1
        self.board = [['' for _ in range(3)] for _ in range(3)]
        for y in range(3):
            for x in range(3):
                self.add_item(TicTacToeButton(x, y))

    def check_win(self):
        for i in range(3):
            if self.board[i][0] == self.board[i][1] == self.board[i][2] != '':
                return True
            if self.board[0][i] == self.board[1][i] == self.board[2][i] != '':
                return True
        if self.board[0][0] == self.board[1][1] == self.board[2][2] != '':
            return True
        if self.board[0][2] == self.board[1][1] == self.board[2][0] != '':
            return True
        return False

    def check_tie(self):
        return all(cell != '' for row in self.board for cell in row)


# ─── RPS ──────────────────────────────────────────────────────


class RPSView(discord.ui.View):
    def __init__(self, author):
        super().__init__(timeout=30)
        self.author = author

    @discord.ui.button(label="Rock", emoji="🪨", style=discord.ButtonStyle.primary)
    async def rock(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "rock")

    @discord.ui.button(label="Paper", emoji="📄", style=discord.ButtonStyle.primary)
    async def paper(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "paper")

    @discord.ui.button(label="Scissors", emoji="✂️", style=discord.ButtonStyle.primary)
    async def scissors(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.play(interaction, "scissors")

    async def play(self, interaction: discord.Interaction, user_choice):
        if interaction.user.id != self.author.id:
            return await interaction.response.send_message("Not your game!", ephemeral=True)

        bot_choice = random.choice(["rock", "paper", "scissors"])
        if user_choice == bot_choice:
            result = "tie"
        elif (user_choice == "rock" and bot_choice == "scissors") or \
             (user_choice == "paper" and bot_choice == "rock") or \
             (user_choice == "scissors" and bot_choice == "paper"):
            result = "win"
        else:
            result = "loss"

        msg = f"You chose **{user_choice}**, I chose **{bot_choice}**.\n"
        if result == "win":
            msg += "🎉 **You win!**"
        elif result == "loss":
            msg += "🤖 **I win!**"
        else:
            msg += "🤝 **Tie!**"

        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content=msg, view=self)
        self.stop()


# ─── FAST TYPE ────────────────────────────────────────────────


class FastTypeGame:
    def __init__(self, sentence: str, author_id: int):
        self.sentence = sentence
        self.author_id = author_id
        self.start_time = None
        self.end_time = None
        self.accuracy = 0.0
        self.wpm = 0.0

    def start(self):
        self.start_time = time.time()

    def end(self, user_input: str):
        self.end_time = time.time()
        duration = self.end_time - self.start_time

        original_words = self.sentence.split()
        input_words = user_input.split()

        correct_chars = 0
        total_chars = len(self.sentence)

        for i, word in enumerate(original_words):
            if i < len(input_words) and input_words[i] == word:
                correct_chars += len(word) + 1

        self.accuracy = (correct_chars / total_chars) * 100 if total_chars > 0 else 0

        self.wpm = (len(user_input) / 5) / (duration / 60) if duration > 0 else 0


# ─── BATTLE ───────────────────────────────────────────────────


class BattleView(discord.ui.View):
    def __init__(self, challenger: discord.Member, opponent: discord.Member, bet: int):
        super().__init__(timeout=30)
        self.challenger = challenger
        self.opponent = opponent
        self.bet = bet
        self.accepted = False

    @discord.ui.button(label="Accept Battle", style=discord.ButtonStyle.danger, emoji="⚔️")
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            return await interaction.response.send_message("This challenge isn't for you!", ephemeral=True)
        self.accepted = True
        self.stop()

        c_wallet, _ = await db.get_balance(self.challenger.id, interaction.guild_id)
        o_wallet, _ = await db.get_balance(self.opponent.id, interaction.guild_id)

        if c_wallet < self.bet or o_wallet < self.bet:
            return await interaction.response.edit_message(
                embed=EmbedFactory.error("Battle Cancelled", "One of you doesn't have enough coins!"), view=None)

        await db.update_balance(self.challenger.id, interaction.guild_id, wallet_delta=-self.bet)
        await db.update_balance(self.opponent.id, interaction.guild_id, wallet_delta=-self.bet)

        c_hp = 100
        o_hp = 100
        log_lines = []
        for rd in range(1, 4):
            c_dmg = random.randint(15, 40)
            o_dmg = random.randint(15, 40)
            o_hp -= c_dmg
            c_hp -= o_dmg
            log_lines.append(f"**Round {rd}:** {self.challenger.display_name} hits for `{c_dmg}` | {self.opponent.display_name} hits for `{o_dmg}`")
            if o_hp <= 0 or c_hp <= 0:
                break

        if c_hp > o_hp:
            winner, loser = self.challenger, self.opponent
        elif o_hp > c_hp:
            winner, loser = self.opponent, self.challenger
        else:
            await db.update_balance(self.challenger.id, interaction.guild_id, wallet_delta=self.bet)
            await db.update_balance(self.opponent.id, interaction.guild_id, wallet_delta=self.bet)
            return await interaction.response.edit_message(
                embed=discord.Embed(title="⚔️ Battle — TIE!", description="\n".join(log_lines) + "\n\n**It's a draw! Bets refunded.**", color=Config.COLOR_WARNING),
                view=None
            )

        await db.update_balance(winner.id, interaction.guild_id, wallet_delta=self.bet * 2)
        embed = discord.Embed(
            title=f"⚔️ Battle Result — {winner.display_name} wins!",
            description="\n".join(log_lines) + f"\n\n🏆 **{winner.mention}** wins **{fmt_number(self.bet * 2)}** coins!",
            color=Config.COLOR_SUCCESS
        )
        embed.add_field(name=f"{self.challenger.display_name} HP", value=f"`{max(0, c_hp)}`", inline=True)
        embed.add_field(name=f"{self.opponent.display_name} HP", value=f"`{max(0, o_hp)}`", inline=True)
        await interaction.response.edit_message(embed=embed, view=None)

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.opponent.id:
            return await interaction.response.send_message("This isn't your challenge.", ephemeral=True)
        self.stop()
        await interaction.response.edit_message(embed=EmbedFactory.error("Battle Declined", f"{self.opponent.display_name} ran away!"), view=None)


# ─── COIN RAIN ────────────────────────────────────────────────


class CoinRainButton(discord.ui.View):
    def __init__(self, amount_per_grab: int, total_grabs: int, claimed: set):
        super().__init__(timeout=30)
        self.amount = amount_per_grab
        self.total = total_grabs
        self.claimed: set = claimed

    @discord.ui.button(label="Grab Coins! 💰", style=discord.ButtonStyle.success, emoji="🪙")
    async def grab(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id in self.claimed:
            return await interaction.response.send_message("You already grabbed coins!", ephemeral=True)
        if len(self.claimed) >= self.total:
            button.disabled = True
            return await interaction.response.send_message("All coins have been claimed!", ephemeral=True)
        self.claimed.add(interaction.user.id)
        await db.update_balance(interaction.user.id, interaction.guild_id, wallet_delta=self.amount)
        await interaction.response.send_message(
            f"🪙 You grabbed **{fmt_number(self.amount)}** coins! ({len(self.claimed)}/{self.total} claimed)", ephemeral=True)
        if len(self.claimed) >= self.total:
            button.disabled = True
            await interaction.message.edit(view=self)
            self.stop()


# ─── CONNECT 4 ────────────────────────────────────────────────


EMPTY = "⬛"
RED = "🔴"
BLUE = "🔵"
C4_COLS = 7
C4_ROWS = 6


def c4_check_win(board, piece):
    for r in range(C4_ROWS):
        for c in range(C4_COLS - 3):
            if all(board[r][c + i] == piece for i in range(4)):
                return True
    for r in range(C4_ROWS - 3):
        for c in range(C4_COLS):
            if all(board[r + i][c] == piece for i in range(4)):
                return True
    for r in range(C4_ROWS - 3):
        for c in range(C4_COLS - 3):
            if all(board[r + i][c + i] == piece for i in range(4)):
                return True
    for r in range(3, C4_ROWS):
        for c in range(C4_COLS - 3):
            if all(board[r - i][c + i] == piece for i in range(4)):
                return True
    return False


def c4_render(board):
    header = "1️⃣2️⃣3️⃣4️⃣5️⃣6️⃣7️⃣"
    return header + "\n" + "\n".join("".join(row) for row in board)


class Connect4ColView(discord.ui.View):
    def __init__(self, game: dict):
        super().__init__(timeout=120)
        self.game = game
        for col in range(1, 8):
            btn = discord.ui.Button(label=str(col), style=discord.ButtonStyle.secondary, row=col // 4)
            btn.callback = self._make_callback(col - 1)
            self.add_item(btn)

    def _make_callback(self, col: int):
        async def callback(interaction: discord.Interaction):
            game = self.game
            if interaction.user.id != game["players"][game["turn"]].id:
                return await interaction.response.send_message("It's not your turn!", ephemeral=True)
            board = game["board"]
            placed = False
            for r in range(C4_ROWS - 1, -1, -1):
                if board[r][col] == EMPTY:
                    piece = RED if game["turn"] == 0 else BLUE
                    board[r][col] = piece
                    placed = True
                    break
            if not placed:
                return await interaction.response.send_message("That column is full!", ephemeral=True)

            piece = RED if game["turn"] == 0 else BLUE
            current_player = game["players"][game["turn"]]
            if c4_check_win(board, piece):
                self.stop()
                del _connect4_games[interaction.channel_id]
                return await interaction.response.edit_message(
                    content=c4_render(board) + f"\n\n🏆 **{current_player.display_name}** wins!",
                    view=None
                )
            if all(board[0][c] != EMPTY for c in range(C4_COLS)):
                self.stop()
                del _connect4_games[interaction.channel_id]
                return await interaction.response.edit_message(content=c4_render(board) + "\n\n🤝 **It's a tie!**", view=None)

            game["turn"] = 1 - game["turn"]
            next_player = game["players"][game["turn"]]
            turn_emoji = RED if game["turn"] == 0 else BLUE
            await interaction.response.edit_message(
                content=c4_render(board) + f"\n\n{turn_emoji} **{next_player.display_name}'s turn**",
                view=self
            )

        return callback


# ─── MAFIA ────────────────────────────────────────────────────


class MafiaJoinView(discord.ui.View):
    def __init__(self, game_data: dict):
        super().__init__(timeout=60)
        self.game_data = game_data

    @discord.ui.button(label="Join Mafia", style=discord.ButtonStyle.success, emoji="🎭")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = interaction.user.id
        if uid in [p["id"] for p in self.game_data["players"]]:
            return await interaction.response.send_message("You're already in the game!", ephemeral=True)
        self.game_data["players"].append({"id": uid, "name": interaction.user.display_name, "alive": True})
        await interaction.response.send_message(
            f"✅ You joined Mafia! ({len(self.game_data['players'])} players)", ephemeral=True)


# ─── UNO ──────────────────────────────────────────────────────


UNO_COLORS = ["🔴", "🔵", "🟡", "🟢"]
UNO_VALUES = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "Skip", "Reverse", "+2"]
UNO_WILDS = ["Wild", "Wild +4"]


def build_uno_deck():
    deck = []
    for color in UNO_COLORS:
        for val in UNO_VALUES:
            deck.append(f"{color} {val}")
            if val != "0":
                deck.append(f"{color} {val}")
    for _ in range(4):
        deck.append("🌈 Wild")
        deck.append("🌈 Wild +4")
    random.shuffle(deck)
    return deck


def uno_card_playable(card: str, top: str) -> bool:
    if card.startswith("🌈"):
        return True
    c_color, c_val = card.split(" ", 1)
    t_color, t_val = top.split(" ", 1)
    return c_color == t_color or c_val == t_val or t_color == "🌈"


class UnoPlayView(discord.ui.View):
    def __init__(self, game: dict):
        super().__init__(timeout=60)
        self.game = game

    @discord.ui.button(label="View My Hand", style=discord.ButtonStyle.primary, emoji="🃏")
    async def view_hand(self, interaction: discord.Interaction, button: discord.ui.Button):
        game = self.game
        uid = interaction.user.id
        if uid not in game["hands"]:
            return await interaction.response.send_message("You're not in this game!", ephemeral=True)
        hand = game["hands"][uid]
        hand_str = "\n".join([f"`{i + 1}.` {card}" for i, card in enumerate(hand)])
        await interaction.response.send_message(
            f"**Your hand ({len(hand)} cards):**\n{hand_str}\n\nTop card: **{game['top']}**\nPlay with `/unoplay <card_number>`",
            ephemeral=True
        )

    @discord.ui.button(label="Draw Card", style=discord.ButtonStyle.secondary, emoji="🎴")
    async def draw_card(self, interaction: discord.Interaction, button: discord.ui.Button):
        game = self.game
        uid = interaction.user.id
        if uid != game["players"][game["turn"]]:
            return await interaction.response.send_message("It's not your turn!", ephemeral=True)
        if not game["deck"]:
            game["deck"] = build_uno_deck()
        card = game["deck"].pop()
        game["hands"][uid].append(card)
        current_idx = game["turn"]
        game["turn"] = (game["turn"] + 1) % len(game["players"])
        next_uid = game["players"][game["turn"]]
        next_member = interaction.guild.get_member(next_uid)
        await interaction.response.send_message(f"You drew **{card}** and passed your turn.", ephemeral=True)
        await interaction.message.edit(
            content=f"🎴 **UNO** | Top card: **{game['top']}**\n<@{next_uid}>'s turn ({len(game['hands'].get(next_uid, []))} cards)",
            view=self
        )


POKEMON_LIST = CONFIG.get("games", {}).get("pokemon", [{"name": "Charmander", "hp": 39, "atk": 52, "emoji": "🔥"}])


# ══════════════════════════════════════════════════════════════
#  COG
# ══════════════════════════════════════════════════════════════


class Games(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.hangman_games: Dict[int, Any] = {}
        self.fasttype_games: Dict[int, Any] = {}

    # ─── SLOTS ────────────────────────────────────────────────────

    @commands.command(name="slots", description="Play the slot machine")
    async def slots(self, ctx: commands.Context, bet: int):
        await ctx.defer()
        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)

        if bet <= 0 or bet > wallet:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Bet", "Not enough coins."),
            )

        symbols = ["🍒", "🍋", "🍊", "🍇", "⭐", "💎", "7️⃣"]
        weights = [30, 25, 20, 15, 5, 3, 2]

        reels = random.choices(symbols, weights=weights, k=3)

        if reels[0] == reels[1] == reels[2]:
            if reels[0] == "💎":
                multiplier = 10
            elif reels[0] == "7️⃣":
                multiplier = 7
            else:
                multiplier = 5
            winnings = bet * multiplier
            result_text = f"🎉 **JACKPOT!** You won {fmt_number(winnings)} coins! ({multiplier}x)"
            color = Config.COLOR_SUCCESS
        elif reels[0] == reels[1] or reels[1] == reels[2] or reels[0] == reels[2]:
            winnings = bet * 2
            result_text = f"✨ Two match! You won {fmt_number(winnings)} coins!"
            color = Config.COLOR_WARNING
        else:
            winnings = -bet
            result_text = f"💸 No match. You lost {fmt_number(bet)} coins."
            color = Config.COLOR_DANGER

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=winnings)

        display = " | ".join(reels)
        embed = EmbedFactory.base("🎰 Slot Machine", f"**[ {display} ]**\n\n{result_text}", color)
        await ctx.send(embed=embed)

    # ─── BLACKJACK ────────────────────────────────────────────────

    @commands.command(name="blackjack", description="Play blackjack")
    async def blackjack(self, ctx: commands.Context, bet: int):
        await ctx.defer()
        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)

        if bet <= 0 or bet > wallet:
            return await ctx.send(
                embed=EmbedFactory.error("Invalid Bet", "Not enough coins."),
            )

        deck = []
        for suit in ["♠", "♥", "♦", "♣"]:
            for value in ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]:
                deck.append(f"{suit}{value}")
        random.shuffle(deck)

        def hand_value(hand):
            value = 0
            aces = 0
            for card in hand:
                if card[1:] in ("J", "Q", "K"):
                    value += 10
                elif card[1:] == "A":
                    aces += 1
                    value += 11
                else:
                    value += int(card[1:])
            while value > 21 and aces:
                value -= 10
                aces -= 1
            return value

        player_hand = [deck.pop(), deck.pop()]
        dealer_hand = [deck.pop(), deck.pop()]

        player_value = hand_value(player_hand)
        while player_value < 17:
            player_hand.append(deck.pop())
            player_value = hand_value(player_hand)

        dealer_value = hand_value(dealer_hand)
        while dealer_value < 17:
            dealer_hand.append(deck.pop())
            dealer_value = hand_value(dealer_hand)

        if player_value > 21:
            result = f"💥 Bust! You lost {fmt_number(bet)} coins."
            winnings = -bet
            color = Config.COLOR_DANGER
        elif dealer_value > 21 or player_value > dealer_value:
            result = f"🎉 You win! +{fmt_number(bet)} coins."
            winnings = bet
            color = Config.COLOR_SUCCESS
        elif player_value == dealer_value:
            result = "🤝 Push! Bet returned."
            winnings = 0
            color = Config.COLOR_WARNING
        else:
            result = f"💔 Dealer wins. You lost {fmt_number(bet)} coins."
            winnings = -bet
            color = Config.COLOR_DANGER

        await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=winnings)

        embed = EmbedFactory.base(
            "🃏 Blackjack — Result",
            f"**Your hand:** {' '.join(player_hand)} ({player_value})\n"
            f"**Dealer:** {' '.join(dealer_hand)} ({dealer_value})\n\n{result}",
            color
        )
        await ctx.send(embed=embed)

    # ─── HANGMAN ──────────────────────────────────────────────────

    @commands.command(name="hangman", description="Play a game of Hangman")
    async def hangman(self, ctx: commands.Context):
        if ctx.guild.id in self.hangman_games:
            return await ctx.send(embed=EmbedFactory.warning("Game in Progress", "A Hangman game is already active in this server."), ephemeral=True)

        await ctx.defer()

        words = ["python", "discord", "programming", "developer", "challenge", "gemini", "claude"]
        word_to_guess = random.choice(words)

        game = HangmanGame(word_to_guess)
        self.hangman_games[ctx.guild.id] = game

        embed = EmbedFactory.info("🎮 Hangman", f"**Word:** `{game.display_word()}`\n"
                                  f"**Incorrect Guesses:** {game.incorrect_guesses}/{game.max_incorrect_guesses}\n"
                                  f"**Guessed Letters:** {', '.join(sorted(game.display_guesses)) or 'None'}\n\n"
                                  f"Guess a letter using `/guess_letter <letter>`!")
        await ctx.send(embed=embed)

    @commands.command(name="guess_letter", description="Guess a letter in the Hangman game")
    async def guess_letter(self, ctx: commands.Context, letter: str):
        game = self.hangman_games.get(ctx.guild.id)
        if not game:
            return await ctx.send(embed=EmbedFactory.error("No Game", "No Hangman game is active. Start one with `/hangman`."), ephemeral=True)

        if not letter.isalpha() or len(letter) != 1:
            return await ctx.send(embed=EmbedFactory.error("Invalid Guess", "Please guess a single letter."), ephemeral=True)

        await ctx.defer()

        if game.guess(letter):
            if game.is_won():
                embed = EmbedFactory.success("🎉 You Won!", f"The word was **{game.word.upper()}**! You guessed it!")
                await ctx.send(embed=embed)
                del self.hangman_games[ctx.guild.id]
            else:
                embed = EmbedFactory.info("🎮 Hangman", f"**Good guess!**\n**Word:** `{game.display_word()}`\n"
                                          f"**Incorrect Guesses:** {game.incorrect_guesses}/{game.max_incorrect_guesses}\n"
                                          f"**Guessed Letters:** {', '.join(sorted(game.display_guesses))}")
                await ctx.send(embed=embed)
        else:
            if game.is_lost():
                embed = EmbedFactory.error("Game Over", f"You ran out of guesses! The word was **{game.word.upper()}**.")
                await ctx.send(embed=embed)
                del self.hangman_games[ctx.guild.id]
            else:
                embed = EmbedFactory.warning("🎮 Hangman", f"**Incorrect guess!**\n**Word:** `{game.display_word()}`\n"
                                            f"**Incorrect Guesses:** {game.incorrect_guesses}/{game.max_incorrect_guesses}\n"
                                            f"**Guessed Letters:** {', '.join(sorted(game.display_guesses))}")
                await ctx.send(embed=embed)

    # ─── TIC TAC TOE ──────────────────────────────────────────────

    @commands.command(name="tictactoe", description="Start a game of Tic-Tac-Toe")
    async def tictactoe(self, ctx: commands.Context, opponent: discord.Member):
        if opponent.bot or opponent.id == ctx.author.id:
            return await ctx.send(embed=EmbedFactory.error("Invalid Opponent", "You cannot play against bots or yourself."), ephemeral=True)

        view = TicTacToeView(ctx.author, opponent)
        await ctx.send(f"❌ {ctx.author.mention} vs ⭕ {opponent.mention}\nIt's {ctx.author.mention}'s turn!", view=view)

    # ─── RPS ──────────────────────────────────────────────────────

    @commands.command(name="rps", description="Play Rock Paper Scissors with buttons")
    async def rps(self, ctx: commands.Context):
        view = RPSView(ctx.author)
        await ctx.send("Choose your weapon:", view=view)

    # ─── FAST TYPE ────────────────────────────────────────────────

    @commands.command(name="fasttype", description="Test your typing speed")
    async def fasttype(self, ctx: commands.Context):
        if ctx.guild.id in self.fasttype_games:
            return await ctx.send(embed=EmbedFactory.warning("Game in Progress", "A Fast Type game is already active in this server."), ephemeral=True)

        await ctx.defer()

        sentences = [
            "The quick brown fox jumps over the lazy dog.",
            "Asynchronous programming requires complex thread management.",
            "Cryptographic protocols ensure data integrity across the network.",
            "Heuristics can improve search efficiency in large state spaces.",
            "Quantum computing leverages superposition and entanglement.",
            "Machine learning models are trained on massive datasets.",
            "Distributed systems provide high availability and fault tolerance.",
            "Full-stack development involves both front-end and back-end logic.",
            "Virtual reality creates immersive simulated environments.",
            "Cloud computing enables scalable on-demand resource provisioning."
        ]
        sentence = random.choice(sentences)

        game = FastTypeGame(sentence, ctx.author.id)
        self.fasttype_games[ctx.guild.id] = game
        game.start()

        embed = EmbedFactory.info("⌨️ Fast Type Challenge", f"Type the following sentence as fast and accurately as you can:\n\n"
                                  f"```\n{sentence}\n```\n"
                                  f"Reply with your typed sentence to finish the challenge.")
        await ctx.send(embed=embed)

    # ─── BATTLE ───────────────────────────────────────────────────

    @commands.command(name="battle", description="Challenge another user to a coin battle")
    async def battle(self, ctx: commands.Context, opponent: discord.Member, bet: int = 100):
        if opponent.bot or opponent.id == ctx.author.id:
            return await ctx.send(embed=EmbedFactory.error("Invalid Target", "You can't battle bots or yourself."), ephemeral=True)
        if bet < 1:
            return await ctx.send(embed=EmbedFactory.error("Invalid Bet", "Minimum bet is 1 coin."), ephemeral=True)

        wallet, _ = await db.get_balance(ctx.author.id, ctx.guild.id)
        if wallet < bet:
            return await ctx.send(embed=EmbedFactory.error("Insufficient Funds", f"You only have {fmt_number(wallet)} coins."), ephemeral=True)

        view = BattleView(ctx.author, opponent, bet)
        embed = discord.Embed(
            title="⚔️ Battle Challenge!",
            description=f"{ctx.author.mention} challenges {opponent.mention} to battle!\n\nBet: **{fmt_number(bet)}** coins each\nLoser loses their coins!",
            color=Config.COLOR_DANGER
        )
        embed.set_footer(text=f"{opponent.display_name}, you have 30 seconds to respond.")
        await ctx.send(content=opponent.mention, embed=embed, view=view)

    # ─── COIN RAIN ────────────────────────────────────────────────

    @commands.command(name="coinrain", description="Start a coin drop event for the server")
    @commands.has_permissions(manage_guild=True)
    async def coinrain(self, ctx: commands.Context, total_coins: int = 5000, max_claimers: int = 10):
        if total_coins < 100:
            return await ctx.send(embed=EmbedFactory.error("Too Low", "Minimum coin rain is 100 coins."), ephemeral=True)
        if max_claimers < 1:
            return await ctx.send(embed=EmbedFactory.error("Invalid", "Need at least 1 claimer slot."), ephemeral=True)

        per_person = total_coins // max_claimers
        claimed: set = set()
        view = CoinRainButton(per_person, max_claimers, claimed)

        embed = discord.Embed(
            title="🌧️ COIN RAIN!",
            description=f"**{ctx.author.mention}** started a coin rain!\n\n💰 **{fmt_number(per_person)}** coins per grab\n👥 First **{max_claimers}** people to click win!\n\n⏰ Lasts **30 seconds**!",
            color=0xFFD700
        )
        embed.set_footer(text="Click the button to grab your coins!")
        await ctx.send(embed=embed, view=view)

    # ─── CONNECT 4 ────────────────────────────────────────────────

    @commands.command(name="connect4", description="Play Connect 4 against another user")
    async def connect4(self, ctx: commands.Context, opponent: discord.Member):
        if opponent.bot or opponent.id == ctx.author.id:
            return await ctx.send(embed=EmbedFactory.error("Invalid Opponent", "You can't play against bots or yourself."), ephemeral=True)
        if ctx.channel.id in _connect4_games:
            return await ctx.send(embed=EmbedFactory.warning("Game Active", "There's already a Connect 4 game in this channel."), ephemeral=True)

        board = [[EMPTY] * C4_COLS for _ in range(C4_ROWS)]
        game = {"board": board, "players": [ctx.author, opponent], "turn": 0}
        _connect4_games[ctx.channel.id] = game
        view = Connect4ColView(game)
        await ctx.send(
            content=c4_render(board) + f"\n\n🔴 **{ctx.author.display_name}** vs 🔵 **{opponent.display_name}**\n🔴 **{ctx.author.display_name}'s turn**",
            view=view
        )

    # ─── WORD CHAIN ──────────────────────────────────────────────

    @commands.command(name="wordchain", description="Start a Word Chain game in this channel")
    async def wordchain(self, ctx: commands.Context):
        if ctx.channel.id in _wordchain_games:
            return await ctx.send(embed=EmbedFactory.warning("Already Running", "There's already a Word Chain game here. End it first."))

        _wordchain_games[ctx.channel.id] = {
            "last_word": None,
            "used_words": set(),
            "last_player": None,
            "started_by": ctx.author.id,
        }
        await ctx.send(embed=discord.Embed(
            title="🔤 Word Chain Started!",
            description=(
                "**Rules:**\n"
                "• Each word must start with the last letter of the previous word\n"
                "• No repeating words\n"
                "• Same player can't go twice in a row\n\n"
                "Type any word to start the chain!"
            ),
            color=Config.COLOR_PRIMARY
        ))

    @commands.command(name="wordchainend", description="End the Word Chain game in this channel")
    async def wordchainend(self, ctx: commands.Context):
        if ctx.channel.id not in _wordchain_games:
            return await ctx.send(embed=EmbedFactory.error("No Game", "No Word Chain game is running here."))
        game = _wordchain_games.pop(ctx.channel.id)
        await ctx.send(embed=discord.Embed(
            title="🔤 Word Chain Ended",
            description=f"Chain length: **{len(game['used_words'])}** words\nLast word: **{game['last_word'] or 'None'}**",
            color=Config.COLOR_INFO
        ))

    # ─── MAFIA ────────────────────────────────────────────────────

    @commands.command(name="mafia", description="Start a text-based Mafia game")
    async def mafia(self, ctx: commands.Context):
        if ctx.guild.id in _mafia_games:
            return await ctx.send(embed=EmbedFactory.warning("Game Active", "A Mafia game is already running in this server."))

        game_data = {"players": [{"id": ctx.author.id, "name": ctx.author.display_name, "alive": True}], "host": ctx.author.id}
        _mafia_games[ctx.guild.id] = game_data

        view = MafiaJoinView(game_data)
        embed = discord.Embed(
            title="🎭 Mafia — Recruiting!",
            description=f"**{ctx.author.mention}** is hosting a game of Mafia!\n\nNeed at least **4 players**. Joining closes in **60 seconds**.\n\nClick below to join!",
            color=0x2C2F33
        )
        await ctx.send(embed=embed, view=view)
        await asyncio.sleep(60)
        view.stop()

        players = game_data["players"]
        if len(players) < 4:
            _mafia_games.pop(ctx.guild.id, None)
            return await ctx.channel.send(embed=EmbedFactory.warning("Mafia Cancelled", f"Not enough players ({len(players)}/4 minimum)."))

        mafia_count = max(1, len(players) // 4)
        roles = ["Mafia"] * mafia_count + ["Villager"] * (len(players) - mafia_count - 1) + ["Detective"]
        random.shuffle(roles)

        role_map = {}
        for player, role in zip(players, roles):
            player["role"] = role
            role_map[player["id"]] = role

        failed_dms = []
        for player in players:
            try:
                member = ctx.guild.get_member(player["id"])
                if member:
                    role_emoji = "🔪" if player["role"] == "Mafia" else ("🕵️" if player["role"] == "Detective" else "👨‍🌾")
                    await member.send(embed=discord.Embed(
                        title=f"🎭 Your Mafia Role: {role_emoji} {player['role']}",
                        description=(
                            "**Mafia:** Eliminate villagers each night. Don't get caught!\n" if player["role"] == "Mafia"
                            else "**Detective:** Each day you can investigate one player. Find the Mafia!\n" if player["role"] == "Detective"
                            else "**Villager:** Vote to eliminate suspicious players each round!\n"
                        ),
                        color=Config.COLOR_DANGER if player["role"] == "Mafia" else Config.COLOR_INFO
                    ))
            except discord.Forbidden:
                failed_dms.append(player["name"])

        player_list = "\n".join([f"• {p['name']}" for p in players])
        embed = discord.Embed(
            title="🎭 Mafia — Game Starting!",
            description=f"**Players ({len(players)}):**\n{player_list}\n\n**Roles have been DMed!**\n\n**Day 1 begins — discuss and vote using `/mafiaelim @user`.**",
            color=0x2C2F33
        )
        if failed_dms:
            embed.add_field(name="⚠️ DM Failed", value=", ".join(failed_dms) + " couldn't receive their roles (DMs closed).")
        await ctx.channel.send(embed=embed)

    @commands.command(name="mafiaelim", description="Vote to eliminate a Mafia player")
    async def mafiaelim(self, ctx: commands.Context, suspect: discord.Member):
        if ctx.guild.id not in _mafia_games:
            return await ctx.send(embed=EmbedFactory.error("No Game", "No Mafia game is running."))
        game = _mafia_games[ctx.guild.id]
        players = game["players"]
        alive = [p for p in players if p["alive"]]
        target = next((p for p in alive if p["id"] == suspect.id), None)
        if not target:
            return await ctx.send(embed=EmbedFactory.error("Invalid Target", "That player isn't in the game or is already eliminated."))

        target["alive"] = False
        role = target.get("role", "Unknown")
        await ctx.send(embed=discord.Embed(
            title="⚔️ Player Eliminated!",
            description=f"**{suspect.display_name}** has been eliminated!\nThey were a **{role}**.",
            color=Config.COLOR_DANGER
        ))

        alive_after = [p for p in players if p["alive"]]
        mafia_alive = [p for p in alive_after if p.get("role") == "Mafia"]
        village_alive = [p for p in alive_after if p.get("role") != "Mafia"]

        if not mafia_alive:
            _mafia_games.pop(ctx.guild.id, None)
            await ctx.channel.send(embed=discord.Embed(
                title="🎉 Village Wins!", description="All Mafia members have been eliminated! The village is safe.", color=Config.COLOR_SUCCESS))
        elif len(mafia_alive) >= len(village_alive):
            _mafia_games.pop(ctx.guild.id, None)
            await ctx.channel.send(embed=discord.Embed(
                title="🔪 Mafia Wins!", description="The Mafia now controls the village. Everyone else is eliminated.", color=Config.COLOR_DANGER))

    # ─── UNO ──────────────────────────────────────────────────────

    @commands.command(name="uno", description="Start an UNO game")
    async def uno(self, ctx: commands.Context):
        if ctx.channel.id in _uno_games:
            return await ctx.send(embed=EmbedFactory.warning("Already Running", "An UNO game is already in this channel."))

        deck = build_uno_deck()
        hand = [deck.pop() for _ in range(7)]
        top = deck.pop()
        while top.startswith("🌈"):
            deck.insert(0, top)
            random.shuffle(deck)
            top = deck.pop()

        game = {
            "deck": deck,
            "hands": {ctx.author.id: hand},
            "players": [ctx.author.id],
            "turn": 0,
            "top": top,
            "direction": 1,
        }
        _uno_games[ctx.channel.id] = game

        view = UnoPlayView(game)
        embed = discord.Embed(
            title="🎴 UNO Game Started!",
            description=(
                f"**{ctx.author.mention}** started UNO!\n\n"
                f"Top card: **{top}**\n\n"
                "Use **View My Hand** to see your cards, then `/unoplay <number>` to play.\n"
                "Use **Draw Card** to draw and pass."
            ),
            color=0xE74C3C
        )
        embed.set_footer(text="Other players: use /unojoin to join!")
        await ctx.send(embed=embed, view=view)

    @commands.command(name="unojoin", description="Join the current UNO game in this channel")
    async def unojoin(self, ctx: commands.Context):
        if ctx.channel.id not in _uno_games:
            return await ctx.send(embed=EmbedFactory.error("No Game", "No UNO game is running here. Start one with `/uno`."))
        game = _uno_games[ctx.channel.id]
        if ctx.author.id in game["players"]:
            return await ctx.send(embed=EmbedFactory.warning("Already In", "You're already in this UNO game."), ephemeral=True)
        hand = [game["deck"].pop() for _ in range(7)]
        game["hands"][ctx.author.id] = hand
        game["players"].append(ctx.author.id)
        await ctx.send(embed=EmbedFactory.success("Joined!", f"{ctx.author.mention} joined the UNO game! ({len(game['players'])} players)"))

    @commands.command(name="unoplay", description="Play a card in UNO")
    async def unoplay(self, ctx: commands.Context, card_number: int):
        if ctx.channel.id not in _uno_games:
            return await ctx.send(embed=EmbedFactory.error("No Game", "No UNO game here."), ephemeral=True)
        game = _uno_games[ctx.channel.id]
        uid = ctx.author.id
        if uid not in game["players"]:
            return await ctx.send(embed=EmbedFactory.error("Not In Game", "You're not in this UNO game."), ephemeral=True)
        if game["players"][game["turn"]] != uid:
            return await ctx.send(embed=EmbedFactory.error("Not Your Turn", "Wait for your turn!"), ephemeral=True)

        hand = game["hands"].get(uid, [])
        idx = card_number - 1
        if idx < 0 or idx >= len(hand):
            return await ctx.send(embed=EmbedFactory.error("Invalid Card", f"Pick a number between 1 and {len(hand)}."), ephemeral=True)

        card = hand[idx]
        if not uno_card_playable(card, game["top"]):
            return await ctx.send(embed=EmbedFactory.error("Can't Play", f"**{card}** can't be played on **{game['top']}**."), ephemeral=True)

        hand.pop(idx)
        game["top"] = card

        if len(hand) == 0:
            _uno_games.pop(ctx.channel.id, None)
            return await ctx.send(embed=discord.Embed(
                title="🎉 UNO — Winner!",
                description=f"**{ctx.author.mention}** played their last card and wins! 🏆",
                color=Config.COLOR_SUCCESS
            ))

        next_turn = (game["turn"] + game["direction"]) % len(game["players"])
        extra_msg = ""

        if "Skip" in card:
            next_turn = (next_turn + game["direction"]) % len(game["players"])
            extra_msg = " — Next player **skipped**!"
        elif "Reverse" in card:
            game["direction"] *= -1
            next_turn = (game["turn"] + game["direction"]) % len(game["players"])
            extra_msg = " — Direction **reversed**!"
        elif "+2" in card:
            draw_uid = game["players"][next_turn]
            drawn = [game["deck"].pop() for _ in range(min(2, len(game["deck"])))]
            game["hands"].setdefault(draw_uid, []).extend(drawn)
            extra_msg = f" — <@{draw_uid}> draws **2 cards**!"
            next_turn = (next_turn + game["direction"]) % len(game["players"])
        elif "+4" in card:
            draw_uid = game["players"][next_turn]
            drawn = [game["deck"].pop() for _ in range(min(4, len(game["deck"])))]
            game["hands"].setdefault(draw_uid, []).extend(drawn)
            extra_msg = f" — <@{draw_uid}> draws **4 cards**!"
            next_turn = (next_turn + game["direction"]) % len(game["players"])

        if len(hand) == 1:
            extra_msg += f" — ⚠️ **{ctx.author.display_name}: UNO!**"

        game["turn"] = next_turn
        next_uid = game["players"][game["turn"]]
        view = UnoPlayView(game)
        await ctx.send(
            content=f"🎴 **{ctx.author.display_name}** played **{card}**{extra_msg}\n\nTop card: **{game['top']}**\n<@{next_uid}>'s turn ({len(game['hands'].get(next_uid, []))} cards)",
            view=view
        )

    # ─── POKEMON ──────────────────────────────────────────────────

    @commands.command(name="pokemon", description="Catch a wild Pokémon and battle it!")
    @cooldown(30)
    async def pokemon(self, ctx: commands.Context):
        await ctx.defer()
        wild = random.choice(POKEMON_LIST).copy()
        wild["current_hp"] = wild["hp"]

        player_mon = random.choice(POKEMON_LIST).copy()
        player_mon["current_hp"] = player_mon["hp"]

        battle_log = [f"A wild **{wild['emoji']} {wild['name']}** appeared! (HP: {wild['hp']})"]
        battle_log.append(f"You send out **{player_mon['emoji']} {player_mon['name']}**! (HP: {player_mon['hp']})")

        for rd in range(1, 6):
            if wild["current_hp"] <= 0 or player_mon["current_hp"] <= 0:
                break
            p_dmg = max(1, random.randint(player_mon["atk"] // 2, player_mon["atk"]))
            w_dmg = max(1, random.randint(wild["atk"] // 2, wild["atk"]))
            wild["current_hp"] = max(0, wild["current_hp"] - p_dmg)
            player_mon["current_hp"] = max(0, player_mon["current_hp"] - w_dmg)
            battle_log.append(
                f"**Round {rd}:** {player_mon['name']} hits `{p_dmg}` dmg | {wild['name']} hits `{w_dmg}` dmg"
            )

        player_won = player_mon["current_hp"] > wild["current_hp"]
        hp_bar_wild = make_bar(max(0, wild["current_hp"]), wild["hp"], 10)
        hp_bar_player = make_bar(max(0, player_mon["current_hp"]), player_mon["hp"], 10)

        if player_won:
            reward = random.randint(50, 300)
            await db.update_balance(ctx.author.id, ctx.guild.id, wallet_delta=reward)
            result_text = f"🏆 **You won!** Earned **{fmt_number(reward)}** coins!"
            color = Config.COLOR_SUCCESS
        else:
            result_text = f"💀 **{wild['name']} won!** Better luck next time."
            color = Config.COLOR_DANGER

        embed = discord.Embed(title="⚡ Pokémon Battle!", color=color)
        embed.add_field(
            name="Battle Log",
            value="\n".join(battle_log[-5:]),
            inline=False
        )
        embed.add_field(
            name=f"{player_mon['emoji']} {player_mon['name']}",
            value=f"HP: `{hp_bar_player}` {max(0, player_mon['current_hp'])}/{player_mon['hp']}",
            inline=True
        )
        embed.add_field(
            name=f"{wild['emoji']} {wild['name']}",
            value=f"HP: `{hp_bar_wild}` {max(0, wild['current_hp'])}/{wild['hp']}",
            inline=True
        )
        embed.add_field(name="Result", value=result_text, inline=False)
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Games(bot))
