"""Audio graphs for the player's private mpv instance."""


NIGHT_DEFAULTS = {"ceiling": -12, "strength": 75, "speech": 55}


def filters(enabled, ceiling=NIGHT_DEFAULTS["ceiling"], strength=NIGHT_DEFAULTS["strength"],
            speech=NIGHT_DEFAULTS["speech"]):
    if not enabled:
        return ""
    ceiling = min(-1, max(-24, ceiling))
    strength = max(0, min(100, strength)) / 100
    speech = max(0, min(100, speech)) / 100
    parts = ["aformat=sample_fmts=fltp:channel_layouts=stereo"]
    if speech:
        # Keep the stereo field and mix the estimated voice channel back into it.
        parts += [
            f"highpass=f={40 + speech*60:.1f}",
            f"dialoguenhance=original=0:enhance={speech*3:.2f}:voice=5",
            "pan=stereo|FL=FL+0.65*FC|FR=FR+0.65*FC",
            f"equalizer=f=2400:t=q:w=0.8:g={speech*4:.2f}",
        ]
    if strength:
        threshold = -18 - 21 * strength
        ratio = 1 + 9 * strength
        makeup = 18 * strength
        parts.append(f"acompressor=threshold={10**(threshold/20):.7f}:ratio={ratio:.2f}"
                     f":attack=6:release=310:knee=4:makeup={10**(makeup/20):.5f}:link=maximum")
    parts.append(f"alimiter=limit={10**(ceiling/20):.8f}:attack=6:release=160:level=0:latency=1")
    return ",".join(parts)
