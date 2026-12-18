# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: CC-BY-SA-4.0

# Shipped at the root of every branding release archive, next to the icon and
# cursor trees it installs from:
#
#   hicolor/scalable/apps/<name>.svg         for dark themes
#   hicolor/<N>x<N>/apps/<name>.png          16 to 512
#   hicolor-light/...                         the same for light themes
#   cursors/Phosphor/...                      dark XCursor theme (35 shapes)
#   cursors/Phosphor-Light/...                light XCursor theme (35 shapes)
#
# phosphor_install_brand_icons(<app id> <branding name> [<app id> <branding name>...])
#
# Installs branding's <branding name> icon, every size and both themes, under
# the app's ID, so the icon name matches the app's .desktop file and AppStream
# id:
#
#   phosphor_install_brand_icons(org.phosphor_works.PlasmaZones plasmazones)
#
# phosphor_install_brand_cursors([<theme>...])
#
# Installs the Phosphor and Phosphor-Light XCursor themes (or only the named
# themes) into the icon theme root, preserving all alias symlinks:
#
#   phosphor_install_brand_cursors()
#
# The destination is ${KDE_INSTALL_ICONDIR}, else ${CMAKE_INSTALL_DATADIR}/icons,
# else share/icons.

set(_PHOSPHOR_BRANDING_ROOT "${CMAKE_CURRENT_LIST_DIR}/..")

function(_phosphor_branding_icon_dir outVar)
    if(DEFINED KDE_INSTALL_ICONDIR)
        set(${outVar} "${KDE_INSTALL_ICONDIR}" PARENT_SCOPE)
    elseif(DEFINED CMAKE_INSTALL_DATADIR)
        set(${outVar} "${CMAKE_INSTALL_DATADIR}/icons" PARENT_SCOPE)
    else()
        set(${outVar} "share/icons" PARENT_SCOPE)
    endif()
endfunction()

function(phosphor_install_brand_icons)
    list(LENGTH ARGN count)
    math(EXPR odd "${count} % 2")
    if(count EQUAL 0 OR odd)
        message(FATAL_ERROR "phosphor_install_brand_icons: give <app id> <branding name> pairs")
    endif()
    _phosphor_branding_icon_dir(iconDir)

    set(args ${ARGN})
    while(args)
        list(POP_FRONT args appId name)
        set(found FALSE)
        foreach(theme hicolor hicolor-light)
            file(GLOB sizes LIST_DIRECTORIES true RELATIVE "${_PHOSPHOR_BRANDING_ROOT}/${theme}"
                 "${_PHOSPHOR_BRANDING_ROOT}/${theme}/*")
            foreach(size IN LISTS sizes)
                foreach(ext svg png)
                    set(file "${_PHOSPHOR_BRANDING_ROOT}/${theme}/${size}/apps/${name}.${ext}")
                    if(EXISTS "${file}")
                        install(FILES "${file}" DESTINATION "${iconDir}/${theme}/${size}/apps"
                                RENAME "${appId}.${ext}")
                        set(found TRUE)
                    endif()
                endforeach()
            endforeach()
        endforeach()
        if(NOT found)
            message(FATAL_ERROR "phosphor_install_brand_icons: branding has no icon named ${name}")
        endif()
    endwhile()
endfunction()

function(phosphor_install_brand_cursors)
    if(NOT IS_DIRECTORY "${_PHOSPHOR_BRANDING_ROOT}/cursors")
        message(FATAL_ERROR
            "phosphor_install_brand_cursors: ${_PHOSPHOR_BRANDING_ROOT}/cursors is missing. "
            "Use a built branding release archive.")
    endif()
    _phosphor_branding_icon_dir(iconDir)
    set(themes ${ARGN})
    if(NOT themes)
        set(themes Phosphor Phosphor-Light)
    endif()

    foreach(theme IN LISTS themes)
        if(theme STREQUAL "." OR theme STREQUAL ".." OR theme MATCHES "[/\\\\]")
            message(FATAL_ERROR "phosphor_install_brand_cursors: invalid cursor theme name '${theme}'")
        endif()
        set(themeDir "${_PHOSPHOR_BRANDING_ROOT}/cursors/${theme}")
        if(NOT EXISTS "${themeDir}/index.theme" OR NOT IS_DIRECTORY "${themeDir}/cursors")
            message(FATAL_ERROR "phosphor_install_brand_cursors: branding has no cursor theme named ${theme}")
        endif()
        install(DIRECTORY "${themeDir}" DESTINATION "${iconDir}")
    endforeach()
endfunction()
