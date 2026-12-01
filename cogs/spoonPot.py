import discord
from discord.ext import commands

import newBDD
from bot import MultiSpoon
from utilities.permissions import is_admin


class SpoonPotCog(commands.GroupCog, group_name="spoon_pot"):
    def __init__(self, bot):
        self.bot: MultiSpoon = bot
        self.bot.tree.error(coro=self.bot.on_app_command_error)

    @is_admin()
    @discord.app_commands.guild_only()
    @discord.app_commands.command(name="set", description="Permet de définir un salon en tant que pot de cuillière")
    @discord.app_commands.rename(channel="salon")
    async def set_command(self, interaction: discord.Interaction, channel: discord.TextChannel):
        guild = await newBDD.get_guild_by_id(interaction.guild.id)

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

        if channel.id == guild.cti_channel:
            await interaction.response.send_message(embed=discord.Embed(
                title=":warning: Ce salon est déjà utilisé pour le Count to Infinity",
                color=discord.Color.yellow()
            ))
            return

        guild.spoon_pot = salon.id
        await newBDD.update_guild(guild)

        await salon.send(embed=discord.Embed(title=":warning: ATTENTION ! N'ENVOYEZ PAS DE MESSAGE", description="Ce salon est là pour vous protéger des bots, tout message envoyé dans ce salon résultera en un ban de la personne", color=discord.Color.red()))
        await interaction.response.send_message(embed=discord.Embed(title=":white_check_mark: Le salon a été configuré comme Pot de cuillères. Tout nouveau message dans ce salon résultera en un bannissement.", color=discord.Color.green()))

    @is_admin()
    @discord.app_commands.guild_only()
    @discord.app_commands.command(name="remove", description="Permet de désactiver le pot de cuillères")
    async def remove_command(self, interaction: discord.Interaction):
        guild = await newBDD.get_guild_by_id(interaction.guild.id)
        guild.spoon_pot = 0
        await newBDD.update_guild(guild)

        await interaction.response.send_message(embed=discord.Embed(
            title=":white_check_mark: Le pot de cuillière a été désactivé. Les membres peuvent de nouveau discuter dans ce salon",
            color=discord.Color.green()))


async def setup(bot: MultiSpoon):
    await bot.add_cog(SpoonPotCog(bot))
