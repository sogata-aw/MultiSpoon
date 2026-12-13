import json
import logging
import logging.handlers
import os
import re
import traceback
from datetime import datetime

import discord
from discord.ext import commands, tasks
from rich.logging import RichHandler

import bdd
import newBDD
from utilities.embeds import embed_add, embed_log
from utilities.webhook import get_webhook
from views import VerifyView


class MultiSpoon(commands.Bot):

    def __init__(self, intents: discord.Intents, update: bool):
        super().__init__(command_prefix="!", intents=intents)
        self.commands_data: dict[str, dict[str, str]] = bdd.load_commands()
        self.createur: int = 649268058652672051
        self.update = update

        # Initialisation du logger

        with open("data/logger.json", 'r') as file:
            logger_settings = json.load(file)

        file_handler = logging.handlers.RotatingFileHandler(
            filename='discord.log',
            encoding='utf-8',
            maxBytes=32 * 1024 * 1024,  # 32 MiB
            backupCount=5,  # Rotate through 5 files
        )

        file_handler.setFormatter(logging.Formatter('[{asctime}] [{levelname:<8}] {name}: {message}', "[%X]", style='{'))

        logging.basicConfig(
            level=logger_settings["level"],
            format=logger_settings["format"],
            datefmt="[%X]",
            handlers=[
                RichHandler(),
                file_handler
            ]
        )

        self.logger = logging.getLogger("BOT_DISCORD")

    async def on_ready(self):

        # Changement du status

        await self.change_presence(status=discord.Status.online, activity=discord.Game(name='/aide'))

        # Affichage des serveurs

        for server in self.guilds:
            self.logger.debug(f'{server.name}(id: {server.id})')

        # Synchronisation des commandes

        self.logger.info("Début de la synchronisation")
        await self.tree.sync()
        self.logger.info("Synchronisation terminée")

        commandes = self.tree.get_commands()

        # Affichage des commandes du bot

        for command in commandes:
            self.logger.debug(
                f"Commande : {command.name}\nDescription : {command.description}\n------------------------")

        self.logger.debug(self.cogs)

        # Lancement des loops

        self.verif_temps.start()

        self.logger.info("MultiSpoon est prêt !")

        if self.update:
            user = await self.fetch_user(self.createur)
            dm_channel = await user.create_dm()
            await dm_channel.send(embed=discord.Embed(title="Le bot a été correctement mis à jour et a redémarré", color=discord.Colour.green()))

    async def on_app_command_error(self, interaction: discord.Interaction, error: discord.app_commands.AppCommandError):

        # Formattage des données

        error_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tb = "".join(traceback.format_exception(type(error), error, error.__traceback__))

        # Notification au développeur

        user = await self.fetch_user(self.createur)
        dm_channel = await user.create_dm()
        await dm_channel.send(
            embed=discord.Embed(title="Une erreur est survenue dans le serveur : " + interaction.guild.name,
                                color=discord.Colour.red()))

        # Formattage du log

        log_entry = (
            f"[{error_time}] ERREUR Slash Command (COG)\n"
            f"Auteur: {interaction.user} (ID: {interaction.user.id})\n"
            f"Guild: {interaction.guild} | Channel: {interaction.channel}\n"
            f"Erreur: {error!r}\n"
            f"\n{tb}\n"
            f"{'-' * 60}\n"
        )

        self.logger.error(log_entry)

        # Ajout de l'erreur au fichier

        with open("errors.log", "a", encoding="utf-8") as f:
            f.write(log_entry)

        # Envoi de l'information à l'utilisateur

        if interaction.response.is_done():
            await interaction.followup.send(
                embed=discord.Embed(title="❌ Une erreur est survenue (suivi).", color=discord.Colour.red()),
                ephemeral=True)
        else:
            await interaction.response.send_message(
                embed=discord.Embed(title="❌ Une erreur est survenue.", color=discord.Colour.red()), ephemeral=True)

    # -----Event-----

    async def on_guild_join(self, guild: discord.Guild):
        await newBDD.add_guild(guild)
        self.logger.info(f"Le serveur {guild.name} a été ajouté à la configuration")

        user = await self.fetch_user(self.createur)
        dm_channel = await user.create_dm()
        await dm_channel.send(embed=await embed_add("Un serveur a ajouté le bot", guild))

    async def on_guild_remove(self, guild: discord.Guild):
        await newBDD.delete_guild(guild.id)
        self.logger.info(f"Le serveur {guild.name} a été supprimé de la configuration")

        user = await self.fetch_user(self.createur)
        dm_channel = await user.create_dm()
        await dm_channel.send(embed=await embed_add("Un serveur a supprimé le bot", guild))

    async def on_member_join(self, member: discord.Member):
        guild = await newBDD.get_guild_by_id(member.guild.id)
        user_verified = await newBDD.is_user_verified(member.id, guild.id)
        if user_verified:
            await member.add_roles(member.guild.get_role(guild.role_after))
        else:
            # Récupération du salon du serveur si configuré
            channel = member.guild.get_channel(guild.verification_channel)
            try:

                # Attribution du rôle au nouveau membre
                await member.add_roles(member.guild.get_role(guild.role_before))

                # Gestion des erreurs
                try:
                    embed = discord.Embed(title="",
                                          description=f"Bienvenue {member.mention} ! Veuillez utiliser la commande `/verify` ou cliquer sur le bouton ci-dessous",
                                          color=discord.Colour.green())
                    embed.set_author(name=member.name, icon_url=member.display_avatar)
                    await channel.send(member.mention, embed=embed, view=VerifyView(self))
                except discord.Forbidden:
                    await channel.send(embed=discord.Embed(
                        title="Le bot n'a pas les permissions nécessaires ! Essayez de mettre son rôle au-dessus des autres",
                        color=discord.Colour.red()))
            except AttributeError:
                await channel.send(embed=discord.Embed(title=":warning: Le bot ne trouve pas le rôle d'arrivée",
                                                       color=discord.Colour.yellow()))

    async def on_member_remove(self, member: discord.Member):
        guild_data = await newBDD.get_guild_by_id(member.guild.id)
        user_verified = await newBDD.is_user_verified(member.id, guild_data.id)
        if not user_verified and guild_data.verification_channel:
            guild = self.get_guild(member.guild.id)
            channel = guild.get_channel(guild_data.verificationChannel)

            def check_msg(msg: discord.Message):
                return (msg.author.name == member.name or
                        member.name.lower() in msg.content.lower()
                        or member.guild.name.lower() in msg.content.lower()
                        or "code" in msg.content.lower()
                        or member.mention in msg.content)

            await channel.purge(limit=50, check=check_msg)

    # Suppression automatique du salon dans les données du bot s'il était temporaire
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        guild = await newBDD.get_guild_by_id(channel.guild.id)
        temp_channel = await newBDD.get_temp_channel(channel.id)
        white_channel = await newBDD.get_white_channel(channel.id, guild.id)

        if temp_channel:
            await newBDD.delete_temp_channel(temp_channel)

        if guild.white_list_active and white_channel:
            await newBDD.delete_channel_from_whitelist(white_channel)

            log_channel = channel.guild.get_channel(guild.log_channel)

            if log_channel:
                await log_channel.send(
                    embed=discord.Embed(title=f"Le salon {channel.mention} a été retiré de la white list",
                                        color=discord.Color.green()))

    # Suppression automatique du rôle dans les données du bot s'il était temporaire
    async def on_guild_role_delete(self, role: discord.Role):
        temp_role = await newBDD.get_temp_role(role.id)
        if temp_role:
            await newBDD.delete_temp_role(temp_role)

    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if after.channel is not None:
            trigger_channel = await newBDD.get_trigger_channel(after.channel.id, member.guild.id)
            if trigger_channel:
                    temp_channel = await member.guild.create_voice_channel(
                        name=f"Salon de {member.display_name}",
                        category=after.channel.category,
                        bitrate=after.channel.bitrate,
                        user_limit=after.channel.user_limit,
                        overwrites=after.channel.overwrites
                    )

                    # Déplacer l’utilisateur dans le nouveau salon
                    await member.move_to(temp_channel)

                    await newBDD.add_triggered_channel(temp_channel.id, member.guild.id)

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        guild_data = await newBDD.get_guild_by_id(message.guild.id)

        if guild_data.spoon_pot and message.channel.id == guild_data.spoon_pot:
            await message.guild.ban(user=message.author, delete_message_seconds=60, reason="Tombé dans le pot de cuillère")
            log_channel = message.guild.get_channel(guild_data.log_channel)
            if log_channel:
                embed = embed_log(
                    f"{message.author.mention} est tombé dans le pot de cuillère et a été banni",
                    message.author,
                )
                await log_channel.send(embed=embed)
            return

        if guild_data.white_list_active:
            white_channel = await newBDD.get_white_channel(message.channel.id, guild_data.id)
            if not white_channel:
                role = message.guild.get_role(guild_data.role_after)
                if role not in message.author.roles:
                    await message.delete()
                    channel = message.guild.get_channel(guild_data.verification_channel)
                    await message.channel.send(content=message.author.mention, embed=discord.Embed(
                        title=f":warning: Vous n'avez pas les droits pour écrire ici, veuillez passer la vérification dans {channel.mention}",
                        color=discord.Colour.yellow()))
                    return

        if guild_data.ows_activated and guild_data.ows_channel == message.channel.id:
            content = message.content.strip()
            if content[0] == "(" and content[len(content) - 1] == ")":
                return



            if len(content.split()) > 1:
                await message.channel.send(embed=discord.Embed(
                        title=":warning: Vous avez donné plus d'un mot",
                        color=discord.Colour.yellow()), mention_author=True, delete_after=30
                )
                return

            if re.search(
                    "^https?:\\/\\/(?:www\\.)?[-a-zA-Z0-9@:%._\\+~#=]{1,256}\\.[a-zA-Z0-9()]{1,6}\\b(?:[-a-zA-Z0-9()@:%_\\+.~#?&\\/=]*)$",
                    content
                ):
                    await message.delete()
                    await message.channel.send(embed=discord.Embed(
                        title=":warning: Vous ne pouvez pas fournir de liens !",
                        color=discord.Colour.yellow()), mention_author=True, delete_after=30
                    )
                    return

            await message.add_reaction("\U00002705")


            guild_data.story = f"{guild_data.story} {content}" if guild_data.story else content
            guild_data.last_user_words = message.author.id

            if content[len(content) - 1] in (".", "?", "!"):
                await message.channel.send(
                    content=f"{message.author.mention} a terminé la phrase ! Voici le résultat: \n\n {guild_data.story}"
                )
                guild_data.story = ""
            await newBDD.update_guild(guild_data)
            return

        if guild_data.cti_activated and message.channel.id == guild_data.cti_channel:
            content = message.content.strip()
            if not content.isdigit():
                return

            if message.author.id == guild_data.cti_last_user:
                await message.add_reaction("\U000026A0")
                await message.channel.send(":warning: **Vous ne pouvez pas compter 2 nombres à la suite**")
                return

            number = int(content)

            if number == guild_data.cti_count + 1:
                guild_data.cti_count += 1
                guild_data.cti_last_user = message.author.id

                await message.add_reaction("\U00002705" if guild_data.cti_count % 100 else "\U0001F389")

            else:
                await message.add_reaction("\U0000274C")

                await message.channel.send(f"{message.author.mention} S'EST TROMPÉ À {guild_data.cti_count} !")

                taille_records = len(newBDD.records[message.guild.id].scores)

                if taille_records > 0 and guild_data.cti_count > newBDD.records[message.guild.id].scores[taille_records - 1]:
                    await message.channel.send("**:tada: Nouveau record établi !**")

                newBDD.records[message.guild.id].add_score(guild_data.cti_count)
                newBDD.save_records()

                guild_data.cti_count = 0
                guild_data.cti_last_user = 0

            await newBDD.update_guild(guild_data)
            return

        linked_channels = await newBDD.get_links(message.channel.id, guild_data.id)
        for linked_channel in linked_channels:
            linked_guild = self.get_guild(linked_channel.linked_guild_id)
            channel = linked_guild.get_channel(linked_channel.linked_channel_id)
            webhook = await get_webhook(channel, "SpoonLink")
            await webhook.send(content=message.content, username=message.author.display_name, avatar_url=message.author.display_avatar.url)

    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        guild = await newBDD.get_guild_by_id(channel.guild.id)
        if guild.on_create_channel:
            await newBDD.add_to_whitelist(channel.id, guild.id)

            log_channel = channel.guild.get_channel(guild.log_channel)

            if log_channel:
                await log_channel.send(
                    embed=discord.Embed(title=f"Le salon {channel.mention} a été ajouté à la white list",
                                        color=discord.Color.green()))

    # Synchronisation avec les cogs
    async def setup_hook(self):
        self.logger.info("Début de l'ajout des commandes")
        for extension in os.listdir("./cogs"):
            if extension.endswith(".py") and not extension.startswith("__"):
                await self.load_extension(f'cogs.{extension[:-3]}')
                self.logger.debug(f"cogs.{extension[:-3]} chargé avec succès !")

        self.logger.info("Ajout des commandes terminée")

    # -----Tasks-----

    @tasks.loop(seconds=1)
    async def verif_temps(self):
        self.logger.debug("Début de la vérification")
        guilds = await newBDD.get_all_guilds()
        for guild in guilds:
            # Récupération du serveur
            serveur = self.get_guild(guild.id)

            # Récupération des rôles et salons temporaire
            temp_salons = await newBDD.get_temp_channels_by_guild_id(guild.id)
            temp_roles = await newBDD.get_temp_roles_by_guild_id(guild.id)
            temp_vocs = await newBDD.get_triggered_channel_by_guild_id(guild.id)

            for salon in temp_salons:
                # Si la date est dépassé, alors on récupère le salon pour le supprimer
                if datetime.now().isoformat() > salon.duree:
                    channel = serveur.get_channel(salon.id)
                    await channel.delete()

            for temp_role in temp_roles:
                # Si la date est dépassé, alors on récupère le rôle pour le supprimer
                if datetime.now().isoformat() > temp_role.duree:
                    role = serveur.get_role(temp_role.id)
                    await role.delete()

            for temp_voc in temp_vocs:
                channel = serveur.get_channel(temp_voc.voice_channel_id)
                if channel and len(channel.members) == 0:
                    await channel.delete()
                    await newBDD.delete_triggered_voice_channel(channel.id)

        self.logger.debug("Fin de la vérification")

    @verif_temps.before_loop
    async def before_looping(self):
        await self.wait_until_ready()
