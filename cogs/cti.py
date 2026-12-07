import discord
from discord.ext import commands

from models import Record
import newBDD
from bot import MultiSpoon
from utilities import permissions


class CtiCog(commands.GroupCog, name="cti"):
    def __init__(self, bot: MultiSpoon):
        self.bot = bot
        self.bot.tree.error(coro=self.bot.on_app_command_error)

    @permissions.is_admin()
    @discord.app_commands.command(name="configurer", description="Permet de configurer le salon du Count to Infinity")
    @discord.app_commands.rename(channel="salon")
    @discord.app_commands.describe(channel="Le salon pour le Count To infinity")
    async def configure(self, interaction: discord.Interaction, channel: discord.TextChannel):
        guild = await newBDD.get_guild_by_id(interaction.guild_id)

        if channel.id == guild.ows_channel:
            await interaction.response.send_message(embed=discord.Embed(
                title=":warning: Ce salon est déjà utilisé pour le One Word Story",
                color=discord.Color.yellow()
            ))
            return

        if channel.id == guild.log_channel:
            await interaction.response.send_message(embed=discord.Embed(
                title=":warning: Ce salon est déjà utilisé pour les logs",
                color=discord.Color.yellow()
            ))
            return

        if channel.id == guild.spoon_pot:
            await interaction.response.send_message(embed=discord.Embed(
                title=":warning: Ce salon est déjà utilisé pour le Pot de Cuillières",
                color=discord.Color.yellow()
            ))
            return

        guild.cti_channel = channel.id
        await newBDD.update_guild(guild)

        await interaction.response.send_message(embed=discord.Embed(title=":white_check_mark: Le salon pour Count to Infinity a été configuré", color=discord.Color.green()))


    @permissions.is_admin()
    @discord.app_commands.command(name="activer", description="Permet d'activer Count to Infinity")
    async def activate(self, interaction: discord.Interaction):
        guild = await newBDD.get_guild_by_id(interaction.guild_id)

        if guild.cti_activated:
            await interaction.response.send_message(embed=discord.Embed(title="Count to Infinity est déjà actif", color=discord.Color.yellow()))
            return

        guild.cti_activated = True

        if not newBDD.records.get(interaction.guild_id):
            newBDD.records[interaction.guild_id] = Record(scores=[])
            newBDD.save_records()

        await newBDD.update_guild(guild)

        await interaction.response.send_message(embed=discord.Embed(title=":white_check_mark: Count to Infinity a été activé", color=discord.Color.green()))

    @permissions.is_admin()
    @discord.app_commands.command(name="désactiver", description="Permet de désactiver Count to Infinity")
    async def deactivae(self, interaction: discord.Interaction):
        guild = await newBDD.get_guild_by_id(interaction.guild_id)

        if not guild.cti_activated:
            await interaction.response.send_message(embed=discord.Embed(title="Count to Inifinity n'est pas activé", color=discord.Color.yellow()))
            return

        guild.cti_activated = False
        await newBDD.update_guild(guild)

        await interaction.response.send_message(embed=discord.Embed(title=":white_check_mark: Count to Infinity a été désactivé", color=discord.Color.green()))

    @discord.app_commands.command(name="records", description="Permet d'afficher les 5 meilleurs scores du serveurs")
    async def records(self, interaction: discord.Interaction):
        if not newBDD.records.get(interaction.guild_id):
            await interaction.response.send_message(embed=discord.Embed(title=":warning Il n'y a aucun records", color=discord.Color.yellow()))
            return

        description = ""

        for i in range(len(newBDD.records[interaction.guild_id].scores)):
            description += f"\n### **#{i} `{newBDD.records[interaction.guild_id].scores[i]}`**"

        embed = discord.Embed(title="Meilleurs Scores", color=discord.Color.green(), description=description.strip())


        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(CtiCog(bot))
