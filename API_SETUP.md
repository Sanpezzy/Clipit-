# CLIPIT media and delivery setup

Configure secrets on the host running scripts/start.sh and restart it. Use a private, authenticated installation. Never paste tokens into a script, a media URL, a public repository or a chat. The server reads environment variables directly. A .env file alone does not set them.

## Discover → Find footage, sounds and trends

Search requests send the search term to the selected media provider. The trend filter runs locally. Results are cached in memory by time bucket. Refresh connections checks environment settings, not the validity of a token.

| Source | Host settings | Use |
|---|---|---|
| [NASA](https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf) | None | MP4 footage and MP3 audio when available. Check credits, third-party material, people, trademarks and [usage rules](https://www.nasa.gov/nasa-brand-center/images-and-media/). |
| [Wikipedia](https://wikitech.wikimedia.org/wiki/Analytics/AQS/Pageviews) | None | English pageviews from two days ago, filtered locally. |
| [Hacker News](https://github.com/HackerNews/API) | None | Top eight stories, useful for technology explainers. |
| [Pexels](https://www.pexels.com/api/) | CLIPIT_PEXELS_KEY | Search stock videos. Check attribution and redistribution terms. |
| [Pixabay](https://pixabay.com/api/docs/) | CLIPIT_PIXABAY_KEY | Safe-search stock video. Search results use daily in-memory buckets. Respect caching and request limits. |
| [Freesound](https://freesound.org/docs/api/) | CLIPIT_FREESOUND_KEY and CLIPIT_FREESOUND_USE_APPROVED=1 | CC0 previews only. API use and sound licenses are separate. Commercial API access can require a paid agreement. Enable only once permitted. |
| [YouTube](https://developers.google.com/youtube/v3/docs/videos/list) | CLIPIT_YOUTUBE_API_KEY | US mostPopular chart. This is a platform chart, not a forecast of short-form performance. |
| [Twitch](https://dev.twitch.tv/docs/api/reference/#get-streams) | CLIPIT_TWITCH_CLIENT_ID and CLIPIT_TWITCH_TOKEN | Live streams ranked by viewers. Supply a matching app or user bearer token without the Bearer prefix. |

Review the source at its link. Save and select only authorized items. Selection expires after 15 minutes or eviction. Footage goes into the local stock library (100 MB download, first 90 seconds). Effects go into the local sound library (16 MB download, first 15 seconds). Open the library to load saved sounds. Preview the selection in Originals. Rendering adds the sound at the opening under the voice. Check both source links before approving the result. Trends grant no reuse rights. YouTube and Twitch leads can be added to the separate URL stack for rights review. Access to provider and media CDN hosts is required.

## Distribution → Native scheduling

Direct delivery avoids an intermediary subscription. Provider quotas, account eligibility, app reviews, commercial restrictions and host costs still apply. Only opt into providers whose rules permit your use. These are server adapters, not an OAuth sign-in UI. Grant credentials through the platform developer portals. Renew expiring tokens on the host. Only the YouTube connector refreshes its token at dispatch.

1. Secure the instance with CLIPIT_AUTH_TOKEN (at least 32 private random characters). Keep CLIPIT_LIVE_POSTS unset during setup.
2. Set CLIPIT_DIRECT_PLATFORMS=YouTube,TikTok,Instagram,Facebook or a comma-separated subset with those exact names. Listed platforms never fall back to Upload-Post. Others retain the optional Upload-Post configuration.
3. Configure the corresponding variables below. Verify the intended accounts, privacy, permissions, content disclosures and publishing eligibility in the developer consoles. Use a persistent host with outbound HTTPS and an always-running worker.
4. Set CLIPIT_LIVE_POSTS=1 only when ready. Restart. Review the account shown in Distribution. A displayed ID means configured, not verified. Approve rights, clip and public delivery explicitly for a scheduled time or series. A local plan cannot trigger an upload.

| Platform | Settings and prerequisites |
|---|---|
| [YouTube Shorts](https://developers.google.com/youtube/v3/docs/videos/insert) | CLIPIT_YOUTUBE_ID is the channel ID. Set CLIPIT_YOUTUBE_CLIENT_ID, CLIPIT_YOUTUBE_CLIENT_SECRET and CLIPIT_YOUTUBE_REFRESH_TOKEN with channel read and video upload scopes. The existing read-only check cannot prove upload access. Unverified clients can be restricted to private uploads. Shorts classification is controlled by YouTube. |
| [TikTok](https://developers.tiktok.com/doc/content-posting-api-get-started/) | CLIPIT_TIKTOK_ID is the open_id. CLIPIT_TIKTOK_TOKEN needs user.info.basic and video.publish. Public direct posting requires eligible reviewed apps and compliant creator consent. A private personal uploader may be ineligible. Interactions are disabled. Keep this off if the workflow needs additional controls, labels or disclosures. |
| [Instagram Reels](https://developers.facebook.com/docs/instagram-platform/) | CLIPIT_INSTAGRAM_ID is the professional IG account ID. CLIPIT_INSTAGRAM_TOKEN must authorize content publishing via Facebook Login for that account and its linked Page. Uses resumable upload and waits for container processing. |
| [Facebook Reels](https://developers.facebook.com/docs/video-api/guides/reels-publishing/) | CLIPIT_FACEBOOK_ID is the Page ID. CLIPIT_FACEBOOK_TOKEN must be a Page token with Page publishing permissions. Both Meta adapters default to CLIPIT_GRAPH_VERSION=v24.0. |

Direct uploads use the first 100 characters of the clip title and request public delivery. Leave delivery off when the form cannot express the required audience, commercial or synthetic-media disclosures. Review platform history separately. Accepted means the provider returned a receipt. An unconfirmed result can include an upload that already succeeded. Check the platform before retrying.
