const { Client, GatewayIntentBits, EmbedBuilder } = require('discord.js');

const client = new Client({
    intents: [
        GatewayIntentBits.Guilds,
        GatewayIntentBits.GuildMembers,
        GatewayIntentBits.GuildMessages
    ]
});

const TOKEN = 'MTUwNzc4MTI5MTA2NjY1ODk1Ng.G2-0hR.QtQCHItaEgG0BJMikqJgHh1yR58Pi2Hg_nHaFQ';
const ROLE_ID = '1507779086800392252';
const WELCOME_CHANNEL_ID = '1507779333689839680';

client.on('ready', () => {
    console.log(`Logged in as ${client.user.tag}!`);
});

client.on('guildMemberAdd', async member => {
    try {
        // Add Role
        const role = member.guild.roles.cache.get(ROLE_ID);
        if (role) {
            await member.roles.add(role);
            console.log(`Assigned role to ${member.user.tag}`);
        } else {
            console.log('Role not found!');
        }

        // Send Welcome Message
        const channel = member.guild.channels.cache.get(WELCOME_CHANNEL_ID);
        if (channel) {
            const serverName = '911 addons';
            const memberCount = member.guild.memberCount;

            const welcomeMessage = `**Welcome** ${member}\n**Member : ${memberCount}**\n**${serverName}**`;

            await channel.send(welcomeMessage);
            console.log(`Sent welcome message for ${member.user.tag}`);
        } else {
            console.log('Welcome channel not found!');
        }
    } catch (error) {
        console.error('Error handling guildMemberAdd:', error);
    }
});

client.login(TOKEN);
