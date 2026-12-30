# aes67-nmos: NMOS Node for the AirPlay to AES67 gateway, built against an installed nmos-cpp
# (see build/build-nmoscpp-container.sh).
cmake_minimum_required(VERSION 3.17)
project(aes67-nmos CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
# nmos-cpp-config.cmake does not find_dependency(websocketpp), although its exported targets link websocketpp::websocketpp
find_package(websocketpp REQUIRED)
find_package(nmos-cpp REQUIRED)
add_executable(aes67-nmos
  src/adapter_client.cpp
  src/adapter_status.cpp
  src/auto_resolver.cpp
  src/capabilities.cpp
  src/channel_map.cpp
  src/gateway_settings.cpp
  src/json_access.cpp
  src/main.cpp
  src/node_context.cpp
  src/node_implementation.cpp
  src/node_resources.cpp
  src/node_thread.cpp
  src/patch_validator.cpp
  src/poller.cpp
  src/receiver_activation.cpp
  src/registration_file.cpp
  src/replace_file.cpp
  src/resource_text.cpp
  src/route_activation.cpp
  src/saved_state.cpp
  src/sender_activation.cpp
  src/state_replay.cpp
  src/status_mirror.cpp
  src/transport_state.cpp)
target_link_libraries(aes67-nmos PRIVATE nmos-cpp::nmos-cpp nmos-cpp::compile-settings)
install(TARGETS aes67-nmos RUNTIME DESTINATION bin)
