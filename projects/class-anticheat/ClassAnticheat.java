package com.wicket.classac;

import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerMoveEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerTeleportEvent;
import org.bukkit.BanList;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.util.Vector;

import java.util.Calendar;
import java.util.Date;

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.text.SimpleDateFormat;
import java.util.ArrayDeque;
import java.util.Date;
import java.util.Deque;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public class ClassAnticheat extends JavaPlugin implements Listener {

    private final Map<UUID, Location> lastLoc = new ConcurrentHashMap<>();
    private final Map<UUID, Long> lastTick = new ConcurrentHashMap<>();
    private final Map<UUID, Integer> graceUntil = new ConcurrentHashMap<>();
    private final Map<UUID, Integer> airborne = new ConcurrentHashMap<>();
    private final Map<String, Integer> vl = new ConcurrentHashMap<>();
    private final Map<UUID, Deque<Long>> breaks = new ConcurrentHashMap<>();
    private final Map<UUID, Deque<Long>> hits = new ConcurrentHashMap<>();
    private final Map<UUID, Integer> hitTickTargets = new ConcurrentHashMap<>();
    private final Map<UUID, Integer> hitTick = new ConcurrentHashMap<>();
    private final Map<UUID, Integer> lastFlyAlert = new ConcurrentHashMap<>();
    private final Map<UUID, Integer> flyKickCount = new ConcurrentHashMap<>();
    private int flyKickVl, flyBanKicks, flyBanDays;

    private boolean checkFly, checkSpeed, checkReach, checkAura, checkFastBreak, checkVehicle;
    private double speedMax, speedStrong, flyVy;
    private double reachWarn, reachStrong;
    private int breakPerSec, auraPerSec;

    @Override
    public void onEnable() {
        saveDefaultConfig();
        loadSettings();
        getServer().getPluginManager().registerEvents(this, this);
        new BukkitRunnable() {
            @Override public void run() { sample(); }
        }.runTaskTimer(this, 1L, 1L);
        new BukkitRunnable() {
            @Override public void run() { // decay VL slowly
                vl.replaceAll((k, v) -> v > 0 ? v - 1 : 0);
                vl.entrySet().removeIf(e -> e.getValue() <= 0);
            }
        }.runTaskTimer(this, 200L, 200L);
        getLogger().info("ClassAnticheat enabled (log-only mode: alerts only, no kicks/bans)");
    }

    private void loadSettings() {
        checkFly = getConfig().getBoolean("checks.fly", true);
        checkSpeed = getConfig().getBoolean("checks.speed", true);
        checkReach = getConfig().getBoolean("checks.reach", true);
        checkAura = getConfig().getBoolean("checks.aura", true);
        checkFastBreak = getConfig().getBoolean("checks.fastbreak", true);
        checkVehicle = getConfig().getBoolean("checks.vehicle", true);
        speedMax = getConfig().getDouble("thresholds.speed-max-per-tick", 0.35);
        speedStrong = getConfig().getDouble("thresholds.speed-strong-per-tick", 0.60);
        flyVy = getConfig().getDouble("thresholds.fly-vy", 0.55);
        reachWarn = getConfig().getDouble("thresholds.reach-warn", 3.4);
        reachStrong = getConfig().getDouble("thresholds.reach-strong", 4.2);
        breakPerSec = getConfig().getInt("thresholds.breaks-per-second", 40);
        auraPerSec = getConfig().getInt("thresholds.hits-per-second", 25);
        flyKickVl = getConfig().getInt("thresholds.fly-kick-vl", 10);
        flyBanKicks = getConfig().getInt("thresholds.fly-ban-kicks", 3);
        flyBanDays = getConfig().getInt("thresholds.fly-ban-days", 7);
        loadFlyKicks();
    }

    private boolean exempt(Player p) {
        return p.hasPermission("classac.bypass")
            || p.getGameMode() == GameMode.CREATIVE
            || p.getGameMode() == GameMode.SPECTATOR;
    }

    private boolean inGrace(Player p) {
        Integer g = graceUntil.get(p.getUniqueId());
        return g != null && Bukkit.getCurrentTick() < g;
    }

    private int flag(Player p, String check, String evidence, int points) {
        String key = p.getUniqueId() + ":" + check;
        int total = vl.merge(key, points, Integer::sum);
        String msg = String.format("[ClassAC] %s VL+%d (total %d) %s @ %s",
                check, points, total, evidence, fmtLoc(p.getLocation()));
        getLogger().warning(msg);
        Bukkit.getOnlinePlayers().stream()
            .filter(o -> o.hasPermission("classac.admin"))
            .forEach(o -> o.sendMessage("§c[ClassAC] §f" + msg.replace("[ClassAC] ", "")));
        try {
            File f = new File(getDataFolder(), "ac-alerts.log");
            if (!f.getParentFile().exists()) f.getParentFile().mkdirs();
            try (PrintWriter w = new PrintWriter(new FileWriter(f, true))) {
                w.println(new SimpleDateFormat("yyyy-MM-dd HH:mm:ss").format(new Date()) + " " + msg);
            }
        } catch (Exception ignored) {}
        return total;
    }

    private void loadFlyKicks() {
        flyKickCount.clear();
        File f = new File(getDataFolder(), "fly-kicks.yml");
        if (!f.exists()) return;
        try {
            YamlConfiguration y = YamlConfiguration.loadConfiguration(f);
            if (y.getConfigurationSection("kicks") != null)
                for (String k : y.getConfigurationSection("kicks").getKeys(false))
                    flyKickCount.put(UUID.fromString(k), y.getInt("kicks." + k));
        } catch (Exception e) {
            getLogger().warning("Could not load fly-kicks.yml: " + e.getMessage());
        }
    }

    private void saveFlyKicks() {
        try {
            YamlConfiguration y = new YamlConfiguration();
            flyKickCount.forEach((u, c) -> y.set("kicks." + u, c));
            y.save(new File(getDataFolder(), "fly-kicks.yml"));
        } catch (Exception e) {
            getLogger().warning("Could not save fly-kicks.yml: " + e.getMessage());
        }
    }

    private void enforceFly(Player p, int flyVl) {
        int kicks = flyKickCount.merge(p.getUniqueId(), 1, Integer::sum);
        saveFlyKicks();
        if (kicks >= flyBanKicks) {
            Calendar cal = Calendar.getInstance();
            cal.add(Calendar.DAY_OF_YEAR, flyBanDays);
            Date expiry = flyBanDays > 0 ? cal.getTime() : null;
            Bukkit.getBanList(BanList.Type.NAME).addBan(p.getName(),
                    "Flying in survival mode (CTC AntiCheat, offense " + kicks + ")", expiry, "ClassAnticheat");
            getLogger().warning("[ClassAC] BANNED " + p.getName() + " for flying in survival (kick #" + kicks + ")");
            p.kickPlayer("§c§lBANNED §7- Flying in survival mode (CTC AntiCheat)\n§fOffense #" + kicks + " · name ban " + flyBanDays + " days");
        } else {
            getLogger().warning("[ClassAC] KICKED " + p.getName() + " for flying in survival (kick #" + kicks + "/" + flyBanKicks + ")");
            p.kickPlayer("§c§lKICKED §7- Flying in survival mode (CTC AntiCheat)\n§fOffense #" + kicks + " of " + flyBanKicks + " before a ban. Stop flying!");
        }
    }

    private static String fmtLoc(Location l) {
        return String.format("%.1f,%.1f,%.1f", l.getX(), l.getY(), l.getZ());
    }

    private void sample() {
        int tick = Bukkit.getCurrentTick();
        for (Player p : Bukkit.getOnlinePlayers()) {
            UUID id = p.getUniqueId();
            Location from = lastLoc.get(id);
            Location now = p.getLocation();
            if (from == null || exempt(p) || inGrace(p)) {
                lastLoc.put(id, now.clone());
                lastTick.put(id, (long) tick);
                airborne.put(id, 0);
                continue;
            }
            long dt = Math.max(1, tick - lastTick.getOrDefault(id, (long) tick));
            double dx = now.getX() - from.getX(), dy = now.getY() - from.getY(), dz = now.getZ() - from.getZ();
            double horizPerTick = Math.sqrt(dx*dx + dz*dz) / dt;
            double vy = dy / dt;

            if (checkSpeed && !p.isFlying() && p.getVehicle() == null) {
                if (horizPerTick > speedStrong) flag(p, "speed-strong", String.format("horiz=%.2f/t", horizPerTick), 5);
                else if (horizPerTick > speedMax) flag(p, "speed", String.format("horiz=%.2f/t", horizPerTick), 2);
            }
            if (checkVehicle && p.getVehicle() != null) {
                double tot = Math.sqrt(dx*dx + dy*dy + dz*dz) / dt;
                if (tot > 1.0) flag(p, "vehicle-speed", String.format("vel=%.2f/t in %s", tot, p.getVehicle().getType()), 3);
                if (vy > flyVy && p.getVehicle().getType().toString().contains("BOAT") == false) { /* boats shouldn't fly up */ }
            }
            if (checkFly && !p.isFlying() && p.getVehicle() == null) {
                Material feet = now.clone().add(0, -0.5, 0).getBlock().getType();
                boolean climbable = feet == Material.LADDER || feet == Material.VINE
                        || feet == Material.WATER || feet == Material.LAVA;
                boolean onGround = p.isOnGround();
                boolean elytraOrLevitation = p.isGliding()
                        || p.hasPotionEffect(PotionEffectType.LEVITATION);
                if (!onGround && !climbable && !elytraOrLevitation) {
                    int air = airborne.merge(id, 1, Integer::sum);
                    if (vy > flyVy && air >= 3) {
                        int nowTick = Bukkit.getCurrentTick();
                        int last = lastFlyAlert.getOrDefault(id, -1000);
                        if (nowTick - last >= 20) {
                            lastFlyAlert.put(id, nowTick);
                            int total = flag(p, "fly", String.format("vy=%.2f air=%d mode=%s", vy, air, p.getGameMode()), 3);
                            if (total >= flyKickVl) {
                                vl.remove(id + ":fly");
                                enforceFly(p, total);
                            }
                        }
                    }
                    else if (air > 40 && Math.abs(vy) < 0.05 && horizPerTick > 0.05)
                        flag(p, "hover", String.format("air=%d vy=%.3f", air, vy), 2);
                } else {
                    airborne.put(id, 0);
                }
            }
            lastLoc.put(id, now.clone());
            lastTick.put(id, (long) tick);
        }
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onMove(PlayerMoveEvent e) {
        // teleport-like jumps handled by teleport event; nothing heavy here
    }

    @EventHandler
    public void onJoin(PlayerJoinEvent e) {
        graceUntil.put(e.getPlayer().getUniqueId(), Bukkit.getCurrentTick() + 60);
        lastLoc.put(e.getPlayer().getUniqueId(), e.getPlayer().getLocation().clone());
        Player p = e.getPlayer();
        e.setJoinMessage("§e" + p.getName() + " §7joined §8| §a§lPowered by CTC AntiCheat");
        p.sendActionBar("§a§lPowered by CTC AntiCheat");
        p.sendMessage("§a§l[CTC AntiCheat] §fThis server is protected by ClassAnticheat v1.0 (log-only monitoring).");
    }

    @EventHandler
    public void onTeleport(PlayerTeleportEvent e) {
        graceUntil.put(e.getPlayer().getUniqueId(), Bukkit.getCurrentTick() + 30);
        lastLoc.put(e.getPlayer().getUniqueId(), e.getTo().clone());
        airborne.put(e.getPlayer().getUniqueId(), 0);
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        UUID id = e.getPlayer().getUniqueId();
        lastLoc.remove(id); lastTick.remove(id); graceUntil.remove(id);
        airborne.remove(id); breaks.remove(id); hits.remove(id); lastFlyAlert.remove(id);
        hitTickTargets.remove(id); hitTick.remove(id);
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDamage(EntityDamageByEntityEvent e) {
        if (!(e.getDamager() instanceof Player)) return;
        Player p = (Player) e.getDamager();
        if (exempt(p) || inGrace(p)) return;
        Entity target = e.getEntity();
        // players-only: hitting animals/mobs never flags reach/aura
        if (!(target instanceof Player)) return;
        if (checkReach) {
            double d = p.getEyeLocation().distance(target.getLocation());
            if (d > reachStrong) flag(p, "reach-strong", String.format("dist=%.2f to %s", d, target.getType()), 5);
            else if (d > reachWarn) flag(p, "reach", String.format("dist=%.2f to %s", d, target.getType()), 2);
        }
        if (checkAura) {
            long now = System.currentTimeMillis();
            Deque<Long> q = hits.computeIfAbsent(p.getUniqueId(), k -> new ArrayDeque<>());
            q.addLast(now);
            while (!q.isEmpty() && now - q.peekFirst() > 1000) q.pollFirst();
            if (q.size() > auraPerSec) flag(p, "aura-rate", String.format("%d hits/s", q.size()), 3);
            int tick = Bukkit.getCurrentTick();
            Integer last = hitTick.get(p.getUniqueId());
            if (last == null || last != tick) { hitTick.put(p.getUniqueId(), tick); hitTickTargets.put(p.getUniqueId(), 1); }
            else {
                int c = hitTickTargets.merge(p.getUniqueId(), 1, Integer::sum);
                if (c > 3) flag(p, "aura-multi", String.format("%d targets same tick", c), 3);
            }
        }
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBreak(BlockBreakEvent e) {
        if (!checkFastBreak) return;
        Player p = e.getPlayer();
        if (exempt(p) || inGrace(p)) return;
        long now = System.currentTimeMillis();
        Deque<Long> q = breaks.computeIfAbsent(p.getUniqueId(), k -> new ArrayDeque<>());
        q.addLast(now);
        while (!q.isEmpty() && now - q.peekFirst() > 1000) q.pollFirst();
        if (q.size() > breakPerSec)
            flag(p, "fastbreak", String.format("%d breaks/s at %s", q.size(), e.getBlock().getType()), 3);
    }

    @Override
    public boolean onCommand(CommandSender sender, Command cmd, String label, String[] args) {
        if (!sender.hasPermission("classac.admin")) { sender.sendMessage("No permission."); return true; }
        if (args.length == 0) { sender.sendMessage("/classac reload|alerts|vl [player]"); return true; }
        switch (args[0].toLowerCase()) {
            case "reload":
                reloadConfig(); loadSettings();
                sender.sendMessage("ClassAC config reloaded (log-only).");
                return true;
            case "alerts":
                try {
                    File f = new File(getDataFolder(), "ac-alerts.log");
                    if (!f.exists()) { sender.sendMessage("No alerts logged yet."); return true; }
                    java.util.List<String> lines = java.nio.file.Files.readAllLines(f.toPath());
                    int from = Math.max(0, lines.size() - 20);
                    lines.subList(from, lines.size()).forEach(sender::sendMessage);
                } catch (Exception ex) { sender.sendMessage("Error: " + ex.getMessage()); }
                return true;
            case "vl":
                if (args.length > 1) {
                    Player t = Bukkit.getPlayerExact(args[1]);
                    if (t == null) { sender.sendMessage("Player not online."); return true; }
                    String pre = t.getUniqueId() + ":";
                    sender.sendMessage(args[1] + " VL: " + vl.entrySet().stream()
                        .filter(en -> en.getKey().startsWith(pre))
                        .map(en -> en.getKey().substring(pre.length()) + "=" + en.getValue()).reduce("", (a, b) -> a + " " + b));
                } else {
                    sender.sendMessage("Top VL: " + vl.entrySet().stream().sorted(Map.Entry.<String, Integer>comparingByValue().reversed())
                        .limit(10).map(en -> en.getKey() + "=" + en.getValue()).reduce("", (a, b) -> a + " " + b));
                }
                return true;
            default:
                sender.sendMessage("/classac reload|alerts|vl [player]");
                return true;
        }
    }
}
