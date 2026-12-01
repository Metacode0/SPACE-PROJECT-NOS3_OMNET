require 'cosmos'
require 'cosmos/script'
require 'attack_lib.rb'

class ATTACK_Functional_Test < Cosmos::Test
  def setup
    safe_attack()
  end

  def test_application
      start("tests/attack_app_test.rb")
  end

  def test_device
    start("tests/attack_device_test.rb")
  end

  def teardown
    safe_attack()
  end
end

class ATTACK_Automated_Scenario_Test < Cosmos::Test
  def setup 
    safe_attack()
  end

  def test_AST
      start("tests/attack_ast_test.rb")
  end

  def teardown
    safe_attack()
  end
end

class Attack_Test < Cosmos::TestSuite
  def initialize
      super()
      add_test('ATTACK_Functional_Test')
      add_test('ATTACK_Automated_Scenario_Test')
  end

  def setup
    safe_attack()
  end
  
  def teardown
    safe_attack()
  end
end
