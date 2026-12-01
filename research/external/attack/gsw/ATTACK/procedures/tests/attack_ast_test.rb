require 'cosmos'
require 'cosmos/script'
require "attack_lib.rb"

##
## This script tests the cFS component in an automated scenario.
## Currently this includes: 
##   Hardware failure
##   Hardware status reporting fault
##


##
## Hardware failure
##
ATTACK_TEST_LOOP_COUNT.times do |n|
    # Prepare
    attack_prepare_ast()

    # Disable sim and confirm device error counts increase
    dev_cmd_cnt = tlm("ATTACK ATTACK_HK_TLM DEVICE_COUNT")
    dev_cmd_err_cnt = tlm("ATTACK ATTACK_HK_TLM DEVICE_ERR_COUNT")
    attack_sim_disable()
    check("ATTACK ATTACK_HK_TLM DEVICE_COUNT == #{dev_cmd_cnt}")
    check("ATTACK ATTACK_HK_TLM DEVICE_ERR_COUNT >= #{dev_cmd_err_cnt}")

    # Enable sim and confirm return to nominal operation
    attack_sim_enable()
    confirm_attack_data_loop()
end


##
## Hardware status reporting fault
##
ATTACK_TEST_LOOP_COUNT.times do |n|
    # Prepare
    attack_prepare_ast()

    # Add a fault to status in the simulator
    attack_sim_set_status(255)

    # Confirm that status register and that app disabled itself
    get_attack_hk()
    check("ATTACK ATTACK_HK_TLM DEVICE_STATUS == 255")
    get_attack_hk()
    check("ATTACK ATTACK_HK_TLM DEVICE_ENABLED == 'DISABLED'")
    
    # Clear simulator status fault
    attack_sim_set_status(0)
end
