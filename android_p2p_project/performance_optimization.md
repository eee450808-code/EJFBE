# Performance Optimization Guide for P2P Connect

## Overview
This document outlines performance optimization strategies implemented in the P2P Connect application to ensure smooth operation under various load conditions.

## 1. WebRTC Optimization

### Adaptive Bitrate Control
```kotlin
// In WebRTCManager.kt
class AdaptiveBitrateController {
    private var currentBitrate = 1000000 // 1 Mbps default
    private val minBitrate = 100000     // 100 Kbps
    private val maxBitrate = 5000000    // 5 Mbps
    
    fun adjustBitrate(networkQuality: NetworkQuality) {
        when (networkQuality) {
            NetworkQuality.EXCELLENT -> {
                currentBitrate = minOf(currentBitrate * 1.2f, maxBitrate.toFloat()).toInt()
            }
            NetworkQuality.GOOD -> {
                // Keep current bitrate
            }
            NetworkQuality.POOR -> {
                currentBitrate = maxOf(currentBitrate * 0.8f, minBitrate.toFloat()).toInt()
            }
            NetworkQuality.VERY_POOR -> {
                currentBitrate = minBitrate
            }
        }
        
        // Apply bitrate to video sender
        videoSender?.setParameters(
            videoSender.parameters.apply {
                encodings.forEach { encoding ->
                    encoding.maxBitrateBps = currentBitrate
                }
            }
        )
    }
}
```

### Resolution Scaling
```kotlin
class ResolutionController {
    private val resolutions = listOf(
        Pair(1920, 1080), // Full HD
        Pair(1280, 720),  // HD
        Pair(854, 480),   // SD
        Pair(640, 360)    // Low
    )
    
    private var currentResolutionIndex = 1 // Start with HD
    
    fun adjustResolution(cpuUsage: Float, networkQuality: NetworkQuality) {
        val targetIndex = when {
            cpuUsage > 80f || networkQuality == NetworkQuality.POOR -> {
                minOf(currentResolutionIndex + 1, resolutions.size - 1)
            }
            cpuUsage < 40f && networkQuality == NetworkQuality.EXCELLENT -> {
                maxOf(currentResolutionIndex - 1, 0)
            }
            else -> currentResolutionIndex
        }
        
        if (targetIndex != currentResolutionIndex) {
            currentResolutionIndex = targetIndex
            val (width, height) = resolutions[currentResolutionIndex]
            updateVideoResolution(width, height)
        }
    }
}
```

## 2. CPU and Memory Optimization

### Connection Limits
```kotlin
object ConnectionLimits {
    const val MAX_CONCURRENT_CONNECTIONS = 10
    const val MAX_PARTICIPANTS_PER_SESSION = when (sessionType) {
        SessionType.DESK -> 2
        SessionType.TEAM -> 8
        SessionType.CLASS -> 30
    }
    
    fun canAcceptNewConnection(): Boolean {
        return getCurrentConnectionCount() < MAX_CONCURRENT_CONNECTIONS
    }
}
```

### Memory Management
```kotlin
class MemoryManager {
    private val memoryThreshold = 0.8f // 80% of available memory
    
    fun checkMemoryUsage() {
        val runtime = Runtime.getRuntime()
        val usedMemory = runtime.totalMemory() - runtime.freeMemory()
        val maxMemory = runtime.maxMemory()
        val memoryUsage = usedMemory.toFloat() / maxMemory.toFloat()
        
        if (memoryUsage > memoryThreshold) {
            // Reduce quality or close unnecessary connections
            performMemoryOptimization()
        }
    }
    
    private fun performMemoryOptimization() {
        // 1. Reduce video quality
        resolutionController.forceReduceResolution()
        
        // 2. Clear unused resources
        clearVideoBuffers()
        
        // 3. Garbage collection hint
        System.gc()
        
        // 4. Close idle connections
        closeIdleConnections()
    }
}
```

### CPU Usage Monitoring
```kotlin
class CPUMonitor {
    private var lastCpuTime = 0L
    private var lastUpTime = 0L
    
    fun getCPUUsage(): Float {
        val currentTime = System.currentTimeMillis()
        val cpuTime = getCPUTime()
        
        if (lastUpTime > 0) {
            val cpuUsage = ((cpuTime - lastCpuTime).toFloat() / 
                           (currentTime - lastUpTime).toFloat()) * 100f
            
            lastCpuTime = cpuTime
            lastUpTime = currentTime
            
            return cpuUsage.coerceIn(0f, 100f)
        }
        
        lastCpuTime = cpuTime
        lastUpTime = currentTime
        return 0f
    }
}
```

## 3. Network Optimization

### Connection Quality Assessment
```kotlin
class NetworkQualityAssessment {
    private val rttHistory = mutableListOf<Long>()
    private val packetLossHistory = mutableListOf<Float>()
    
    fun assessQuality(stats: RTCStatsReport): NetworkQuality {
        val rtt = extractRTT(stats)
        val packetLoss = extractPacketLoss(stats)
        
        rttHistory.add(rtt)
        packetLossHistory.add(packetLoss)
        
        // Keep only last 10 measurements
        if (rttHistory.size > 10) {
            rttHistory.removeAt(0)
            packetLossHistory.removeAt(0)
        }
        
        val avgRTT = rttHistory.average()
        val avgPacketLoss = packetLossHistory.average()
        
        return when {
            avgRTT < 50 && avgPacketLoss < 0.01 -> NetworkQuality.EXCELLENT
            avgRTT < 150 && avgPacketLoss < 0.05 -> NetworkQuality.GOOD
            avgRTT < 300 && avgPacketLoss < 0.1 -> NetworkQuality.POOR
            else -> NetworkQuality.VERY_POOR
        }
    }
}
```

### Bandwidth Management
```kotlin
class BandwidthManager {
    private val maxBandwidthPerConnection = 2000000 // 2 Mbps
    private val totalBandwidthLimit = 10000000      // 10 Mbps
    
    fun allocateBandwidth(connectionCount: Int): Int {
        val availableBandwidth = totalBandwidthLimit / connectionCount
        return minOf(availableBandwidth, maxBandwidthPerConnection)
    }
    
    fun adjustForNetworkConditions(quality: NetworkQuality): Float {
        return when (quality) {
            NetworkQuality.EXCELLENT -> 1.0f
            NetworkQuality.GOOD -> 0.8f
            NetworkQuality.POOR -> 0.5f
            NetworkQuality.VERY_POOR -> 0.3f
        }
    }
}
```

## 4. Signaling Server Optimization

### Connection Pooling
```javascript
// In signaling server
class ConnectionPool {
    constructor(maxConnections = 1000) {
        this.maxConnections = maxConnections;
        this.activeConnections = new Map();
        this.connectionQueue = [];
    }
    
    addConnection(ws, userId) {
        if (this.activeConnections.size >= this.maxConnections) {
            // Close oldest idle connection
            this.closeOldestIdleConnection();
        }
        
        this.activeConnections.set(userId, {
            ws: ws,
            lastActivity: Date.now(),
            isIdle: false
        });
    }
    
    closeOldestIdleConnection() {
        let oldestTime = Date.now();
        let oldestUserId = null;
        
        for (const [userId, connection] of this.activeConnections) {
            if (connection.isIdle && connection.lastActivity < oldestTime) {
                oldestTime = connection.lastActivity;
                oldestUserId = userId;
            }
        }
        
        if (oldestUserId) {
            const connection = this.activeConnections.get(oldestUserId);
            connection.ws.close();
            this.activeConnections.delete(oldestUserId);
        }
    }
}
```

### Message Batching
```javascript
class MessageBatcher {
    constructor(batchSize = 10, flushInterval = 100) {
        this.batchSize = batchSize;
        this.flushInterval = flushInterval;
        this.messageQueue = [];
        this.timer = null;
    }
    
    addMessage(message) {
        this.messageQueue.push(message);
        
        if (this.messageQueue.length >= this.batchSize) {
            this.flush();
        } else if (!this.timer) {
            this.timer = setTimeout(() => this.flush(), this.flushInterval);
        }
    }
    
    flush() {
        if (this.messageQueue.length > 0) {
            const batch = this.messageQueue.splice(0);
            this.processBatch(batch);
        }
        
        if (this.timer) {
            clearTimeout(this.timer);
            this.timer = null;
        }
    }
}
```

## 5. Database Optimization

### Query Optimization
```javascript
// Optimized session queries
class SessionQueries {
    static async getActiveSessionsOptimized() {
        return await db.query(`
            SELECT s.*, COUNT(p.user_id) as participant_count
            FROM sessions s
            LEFT JOIN participants p ON s.session_id = p.session_id
            WHERE s.is_active = true
            AND s.created_at > NOW() - INTERVAL 24 HOUR
            GROUP BY s.session_id
            ORDER BY s.created_at DESC
            LIMIT 100
        `);
    }
    
    static async cleanupExpiredSessions() {
        return await db.query(`
            DELETE FROM sessions 
            WHERE is_active = false 
            OR created_at < NOW() - INTERVAL 7 DAY
        `);
    }
}
```

### Caching Strategy
```javascript
const Redis = require('redis');
const redis = Redis.createClient();

class CacheManager {
    static async getSession(sessionId) {
        // Try cache first
        const cached = await redis.get(`session:${sessionId}`);
        if (cached) {
            return JSON.parse(cached);
        }
        
        // Fallback to database
        const session = await db.getSession(sessionId);
        if (session) {
            // Cache for 1 hour
            await redis.setex(`session:${sessionId}`, 3600, JSON.stringify(session));
        }
        
        return session;
    }
    
    static async invalidateSession(sessionId) {
        await redis.del(`session:${sessionId}`);
    }
}
```

## 6. Mobile-Specific Optimizations

### Battery Optimization
```kotlin
class BatteryOptimizer {
    fun optimizeForBattery() {
        // Reduce frame rate when on battery
        if (isBatteryLow()) {
            videoSource.adaptOutputFormat(
                width = 640,
                height = 360,
                framerate = 15 // Reduced from 30 FPS
            )
        }
        
        // Use hardware encoding when available
        if (isHardwareEncodingAvailable()) {
            enableHardwareEncoding()
        }
        
        // Reduce background processing
        reduceBackgroundTasks()
    }
    
    private fun isBatteryLow(): Boolean {
        val batteryManager = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
        val batteryLevel = batteryManager.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        return batteryLevel < 20
    }
}
```

### Background Mode Optimization
```kotlin
class BackgroundModeManager {
    fun enterBackgroundMode() {
        // Pause video transmission
        videoTrack?.setEnabled(false)
        
        // Reduce audio quality
        audioSource.setVolume(0.5)
        
        // Increase heartbeat interval
        signalingClient.setHeartbeatInterval(30000) // 30 seconds
        
        // Clear video buffers
        clearVideoBuffers()
    }
    
    fun enterForegroundMode() {
        // Resume video transmission
        videoTrack?.setEnabled(true)
        
        // Restore audio quality
        audioSource.setVolume(1.0)
        
        // Restore normal heartbeat
        signalingClient.setHeartbeatInterval(5000) // 5 seconds
    }
}
```

## 7. Performance Monitoring

### Metrics Collection
```kotlin
class PerformanceMetrics {
    private val metrics = mutableMapOf<String, Any>()
    
    fun recordMetric(name: String, value: Any) {
        metrics[name] = value
        
        // Send to analytics if needed
        if (shouldReportMetrics()) {
            reportToAnalytics(name, value)
        }
    }
    
    fun getMetricsReport(): Map<String, Any> {
        return mapOf(
            "cpu_usage" to getCPUUsage(),
            "memory_usage" to getMemoryUsage(),
            "network_quality" to getNetworkQuality(),
            "active_connections" to getActiveConnectionCount(),
            "video_resolution" to getCurrentVideoResolution(),
            "bitrate" to getCurrentBitrate(),
            "frame_rate" to getCurrentFrameRate(),
            "packet_loss" to getPacketLoss(),
            "rtt" to getRTT()
        )
    }
}
```

## 8. Testing Performance Optimizations

### Performance Test Suite
```kotlin
class PerformanceTestSuite {
    @Test
    fun testCPUUsageUnderLoad() {
        val cpuMonitor = CPUMonitor()
        
        // Simulate high load
        repeat(10) {
            createVideoConnection()
        }
        
        val cpuUsage = cpuMonitor.getCPUUsage()
        assertTrue("CPU usage should be under 80%", cpuUsage < 80f)
    }
    
    @Test
    fun testMemoryLeaks() {
        val initialMemory = getMemoryUsage()
        
        // Create and destroy connections
        repeat(100) {
            val connection = createConnection()
            connection.close()
        }
        
        System.gc()
        Thread.sleep(1000)
        
        val finalMemory = getMemoryUsage()
        val memoryIncrease = finalMemory - initialMemory
        
        assertTrue("Memory increase should be minimal", memoryIncrease < 50 * 1024 * 1024) // 50MB
    }
}
```

## 9. Configuration Recommendations

### Production Settings
```properties
# WebRTC Configuration
webrtc.max_bitrate=2000000
webrtc.min_bitrate=100000
webrtc.default_resolution=1280x720
webrtc.max_frame_rate=30
webrtc.enable_hardware_encoding=true

# Connection Limits
max_concurrent_connections=100
max_participants_per_session_desk=2
max_participants_per_session_team=8
max_participants_per_session_class=30

# Performance Thresholds
cpu_usage_threshold=80
memory_usage_threshold=80
network_quality_check_interval=5000

# Optimization Features
enable_adaptive_bitrate=true
enable_resolution_scaling=true
enable_background_optimization=true
enable_battery_optimization=true
```

## 10. Monitoring and Alerting

### Key Performance Indicators (KPIs)
- CPU usage < 80%
- Memory usage < 80%
- Network RTT < 200ms
- Packet loss < 5%
- Connection success rate > 95%
- Video quality score > 3.5/5
- Audio quality score > 4.0/5

### Alerting Thresholds
- Critical: CPU > 90%, Memory > 90%, RTT > 500ms
- Warning: CPU > 80%, Memory > 80%, RTT > 300ms
- Info: Connection drops, Quality degradation

This performance optimization guide ensures that P2P Connect maintains excellent performance across various devices and network conditions while providing the best possible user experience.

