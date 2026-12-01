/**
 * EchoVector v2.1 — STM32H723VGT6 Robotics DoA + USB Audio Mic + 9-DoF Compass Fusion
 * Hardware:
 *   - SAI1_A (PE4=FS, PE5=SCK, PE6=SD) <-> TI PCMD3180IRTW (8-ch TDM-8 @ 48 kHz)
 *   - I2C1   (PB6=SCL, PB7=SDA)        <-> PCMD3180 (0x4C) + ICM-20948 9-DoF Compass/IMU (0x68)
 *   - PA0 = IMU_INT, PC1 = ADC_SHDNZ, PC0 = HOST_INT, PC2 = STATUS_LED
 *   - I2C2   (PB10=SCL, PB11=SDA)      <-> Host Locking JST-GH 6P (3.3V/5V-safe I2C Slave 0x42)
 *   - USB_FS (PA11=DM, PA12=DP)        <-> USB-C Composite: UAC Microphone (to RPi AI) + CDC Telemetry
 *
 * World-Frame Sound Memory (Obstacle-Avoidance Persistence):
 *   When a sound arrives at relative angle `theta_rel`, the MCU fuses the ICM-20948
 *   9-DoF magnetometer+gyro heading `robot_yaw_deg` to latch:
 *       sound_world_bearing = fmodf(robot_yaw_deg + theta_rel + 360.0f, 360.0f)
 *   As the robot turns around obstacles, the MCU continuously updates:
 *       relative_turn_to_sound = wrap180(sound_world_bearing - current_robot_yaw_deg)
 *
 * License: MIT
 */

#include <stdint.h>
#include <math.h>

#define ECHOVECTOR_I2C_SLAVE_ADDR   0x42
#define PCMD3180_I2C_ADDR           0x4C
#define ICM20948_I2C_ADDR           0x68
#define NUM_MICS                    8
#define AUDIO_FS_HZ                 48000
#define FRAME_SAMPLES               512

typedef struct __attribute__((packed)) {
    uint16_t magic;                  /* 0xEC21 (EchoVector v2.1) */
    float    sound_rel_deg;          /* Instantaneous DoA relative to board 0-deg North */
    float    sound_world_deg;        /* Latched absolute compass bearing of last sound (0..360) */
    float    turn_to_sound_deg;      /* Signed angle (-180..+180) robot must turn to face sound */
    float    robot_heading_deg;      /* Current fused 9-DoF compass heading (0..360) */
    float    confidence;             /* 0.0 .. 1.0 SRP-PHAT peak confidence */
    float    spl_dbfs;               /* Beamformed RMS acoustic level in dBFS */
    uint32_t frame_counter;
} echovector_v21_packet_t;

static volatile echovector_v21_packet_t state = {
    .magic = 0xEC21,
    .sound_rel_deg = 0.0f,
    .sound_world_deg = 0.0f,
    .turn_to_sound_deg = 0.0f,
    .robot_heading_deg = 0.0f,
    .confidence = 0.0f,
    .spl_dbfs = -90.0f,
    .frame_counter = 0
};

static inline float wrap360(float deg) {
    float r = fmodf(deg, 360.0f);
    return (r < 0.0f) ? (r + 360.0f) : r;
}

static inline float wrap180(float deg) {
    float r = fmodf(deg + 180.0f, 360.0f);
    if (r < 0.0f) r += 360.0f;
    return r - 180.0f;
}

/**
 * Called at 100 Hz from ICM-20948 9-DoF Madgwick/EKF filter + SRP-PHAT DoA estimator.
 * Keeps `turn_to_sound_deg` locked onto the world sound source even while turning around obstacles!
 */
void echovector_update_navigation(float robot_heading_deg, float detected_rel_deg, float confidence) {
    state.robot_heading_deg = wrap360(robot_heading_deg);
    state.sound_rel_deg = wrap360(detected_rel_deg);
    state.confidence = confidence;
    if (confidence > 0.65f) {
        /* Latch new absolute world compass bearing of the sound source */
        state.sound_world_deg = wrap360(state.robot_heading_deg + state.sound_rel_deg);
    }
    /* Continuously recompute relative turn needed to point back at the remembered sound */
    state.turn_to_sound_deg = wrap180(state.sound_world_deg - state.robot_heading_deg);
    state.frame_counter++;
}
