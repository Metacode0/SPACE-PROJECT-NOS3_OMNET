require 'cosmos'
require 'cosmos/script'
require "attack_lib.rb"

##
## This script tests the cFS component device functionality.
## Currently this includes: 
##   Enable / disable, control hardware communications
##   Configuration, reconfigure attack instrument register
##


##
## Enable / disable, control hardware communications
##
ATTACK_TEST_LOOP_COUNT.times do |n|
    # Get to known state
    safe_attack()

    # Manually command to disable when already disabled
    cmd_cnt = tlm("ATTACK ATTACK_HK_TLM CMD_COUNT")
    cmd_err_cnt = tlm("ATTACK ATTACK_HK_TLM CMD_ERR_COUNT")
    cmd("ATTACK ATTACK_DISABLE_CC")
    get_attack_hk()
    check("ATTACK ATTACK_HK_TLM CMD_COUNT == #{cmd_cnt}")
    check("ATTACK ATTACK_HK_TLM CMD_ERR_COUNT == #{cmd_err_cnt+1}")

    # Enable
    enable_attack()

    # Confirm device counters increment without errors
    confirm_attack_data_loop()

    # Manually command to enable when already enabled
    cmd_cnt = tlm("ATTACK ATTACK_HK_TLM CMD_COUNT")
    cmd_err_cnt = tlm("ATTACK ATTACK_HK_TLM CMD_ERR_COUNT")
    cmd("ATTACK ATTACK_ENABLE_CC")
    get_attack_hk()
    check("ATTACK ATTACK_HK_TLM CMD_COUNT == #{cmd_cnt}")
    check("ATTACK ATTACK_HK_TLM CMD_ERR_COUNT == #{cmd_err_cnt+1}")

    # Reconfirm data remains as expected
    confirm_attack_data_loop()

    # Disable
    disable_attack()
end


##
##   Configuration, reconfigure attack instrument register
##
ATTACK_TEST_LOOP_COUNT.times do |n|
    # Get to known state
    safe_attack()

    # Confirm configuration command denied if disabled
    cmd_cnt = tlm("ATTACK ATTACK_HK_TLM CMD_COUNT")
    cmd_err_cnt = tlm("ATTACK ATTACK_HK_TLM CMD_ERR_COUNT")
    cmd("ATTACK ATTACK_CONFIG_CC with DEVICE_CONFIG 10")
    get_attack_hk()
    check("ATTACK ATTACK_HK_TLM CMD_COUNT == #{cmd_cnt}")
    check("ATTACK ATTACK_HK_TLM CMD_ERR_COUNT == #{cmd_err_cnt+1}")
    
    # Enable
    enable_attack()

    # Set configuration
    attack_cmd("ATTACK ATTACK_CONFIG_CC with DEVICE_CONFIG #{n+1}")
    check("ATTACK ATTACK_HK_TLM DEVICE_CONFIG == #{n+1}")
end
