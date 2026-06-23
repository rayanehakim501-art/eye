"""Fix: Convert non-essential hybrid commands to prefix-only commands."""
import re

with open("godseye_merged.py", "r", encoding="utf-8") as f:
    content = f.read()

# Commands to convert from hybrid_command to command (prefix-only)
prefix_only = [
    "fasttype", "hangman", "guess_letter", "tictactoe", "rps", "trivia", "guess",
    "connect4", "wordchain", "wordchainend", "mafia", "mafiaelim", "uno", "unojoin", "unoplay",
    "pokemon", "battle", "slots", "blackjack", "coinrain", "wouldyourather", "truth", "dare",
    "neverhaveiever", "8ball", "roll", "coinflip", "meme", "fact", "bassboost", "nightcore",
    "gamble", "rob", "crime", "heist", "trade", "market", "auction",
    "weeklyxp", "activityrank", "time", "weather", "translate", "define", "calculate",
    "membercount", "slowmode", "serverinfo", "userinfo", "avatar", "banner", "serverassets",
    "serveraudit", "serverstats", "osint", "scanlink", "lore", "serverinsights",
    "sentiment", "ghostpingtracker", "messages", "joins", "leaves", "voicestats", "heatmap",
    "growth", "topchannels", "investigate", "trustscore", "serverhealth", "raidscan",
    "forensics", "socialgraph", "messageheatmap", "threatlevel", "ticketai",
    "summarize", "giveaway", "search",
]

# Use string replacement for exact patterns
# Pattern: @bot.hybrid_command(name="XXX" ...
# Replace with: @bot.command(name="XXX" ...
count = 0
for cmd in prefix_only:
    # Build patterns: match hybrid_command(name="cmd" ...) 
    # We use a simple approach: find the exact string and replace hybrid_command with command
    old = f'@bot.hybrid_command(name="{cmd}"'
    new = f'@bot.command(name="{cmd}"'
    if old in content:
        content = content.replace(old, new)
        count += 1

print(f"Converted {count}/94 commands from hybrid_command to prefix-only command")

with open("godseye_merged.py", "w", encoding="utf-8") as f:
    f.write(content)

print("Done!")