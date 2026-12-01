# Library for ATTACK Target
require 'cosmos'
require 'cosmos/script'

#
# Definitions
#
ATTACK_CMD_SLEEP = 0.25
ATTACK_RESPONSE_TIMEOUT = 5
ATTACK_TEST_LOOP_COUNT = 1
ATTACK_DEVICE_LOOP_COUNT = 5

#
# Functions
#
def get_attack_hk()
    cmd("ATTACK ATTACK_REQ_HK")
    wait_check_packet("ATTACK", "ATTACK_HK_TLM", 1, ATTACK_RESPONSE_TIMEOUT)
    sleep(ATTACK_CMD_SLEEP)
end

def get_attack_data()
    cmd("ATTACK ATTACK_REQ_DATA")
    wait_check_packet("ATTACK", "ATTACK_DATA_TLM", 1, ATTACK_RESPONSE_TIMEOUT)
    sleep(ATTACK_CMD_SLEEP)
end

def attack_cmd(*command)
    count = tlm("ATTACK ATTACK_HK_TLM CMD_COUNT") + 1

    if (count == 256)
        count = 0
    end

    cmd(*command)
    get_attack_hk()
    current = tlm("ATTACK ATTACK_HK_TLM CMD_COUNT")
    if (current != count)
        # Try again
        cmd(*command)
        get_attack_hk()
        current = tlm("ATTACK ATTACK_HK_TLM CMD_COUNT")
        if (current != count)
            # Third times the charm
            cmd(*command)
            get_attack_hk()
            current = tlm("ATTACK ATTACK_HK_TLM CMD_COUNT")
        end
    end
    check("ATTACK ATTACK_HK_TLM CMD_COUNT >= #{count}")
end

def enable_attack()
    # Send command
    attack_cmd("ATTACK ATTACK_ENABLE_CC")
    # Confirm
    check("ATTACK ATTACK_HK_TLM DEVICE_ENABLED == 'ENABLED'")
end

def disable_attack()
    # Send command
    attack_cmd("ATTACK ATTACK_DISABLE_CC")
    # Confirm
    check("ATTACK ATTACK_HK_TLM DEVICE_ENABLED == 'DISABLED'")
end

def safe_attack()
    get_attack_hk()
    state = tlm("ATTACK ATTACK_HK_TLM DEVICE_ENABLED")
    if (state != "DISABLED")
        disable_attack()
    end
end

def confirm_attack_data()
    dev_cmd_cnt = tlm("ATTACK ATTACK_HK_TLM DEVICE_COUNT")
    dev_cmd_err_cnt = tlm("ATTACK ATTACK_HK_TLM DEVICE_ERR_COUNT")
    
    get_attack_data()
    # Note these checks assume default simulator configuration
    raw_x = tlm("ATTACK ATTACK_DATA_TLM RAW_ATTACK_X")
    check("ATTACK ATTACK_DATA_TLM RAW_ATTACK_Y >= #{raw_x*2}")
    check("ATTACK ATTACK_DATA_TLM RAW_ATTACK_Z >= #{raw_x*3}")

    get_attack_hk()
    check("ATTACK ATTACK_HK_TLM DEVICE_COUNT >= #{dev_cmd_cnt}")
    check("ATTACK ATTACK_HK_TLM DEVICE_ERR_COUNT == #{dev_cmd_err_cnt}")
end

def confirm_attack_data_loop()
    ATTACK_DEVICE_LOOP_COUNT.times do |n|
        confirm_attack_data()
    end
end

#
# Simulator Functions
#
def attack_prepare_ast()
    # Get to known state
    safe_attack()

    # Enable
    enable_attack()

    # Confirm data
    confirm_attack_data_loop()
end

def attack_sim_enable()
    cmd("SIM_CMDBUS_BRIDGE ATTACK_SIM_ENABLE")
end

def attack_sim_disable()
    cmd("SIM_CMDBUS_BRIDGE ATTACK_SIM_DISABLE")
end

def attack_sim_set_status(status)
    cmd("SIM_CMDBUS_BRIDGE ATTACK_SIM_SET_STATUS with STATUS #{status}")
end
