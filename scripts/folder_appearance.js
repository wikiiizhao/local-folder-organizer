#!/usr/bin/osascript -l JavaScript

ObjC.import("AppKit");
ObjC.import("Foundation");

var CANVAS_PIXELS = 1024;
var CANVAS_SIZE = $.NSMakeSize(CANVAS_PIXELS, CANVAS_PIXELS);
var CANVAS_RECT = $.NSMakeRect(0, 0, CANVAS_PIXELS, CANVAS_PIXELS);
var NATIVE_FOLDER_CUSTOMIZATION_MAJOR = 26;

function fail(message) {
    throw new Error(message);
}

function isNil(object) {
    return object === undefined || object === null || object.js === undefined;
}

function optionalArgument(value) {
    return value === "-" ? null : value;
}

function parseColor(hex) {
    var cleaned = String(hex).replace(/^#/, "");
    if (!/^[0-9a-fA-F]{6}$/.test(cleaned)) {
        fail("无效颜色：" + hex);
    }
    var value = parseInt(cleaned, 16);
    return {
        red: ((value >> 16) & 255) / 255,
        green: ((value >> 8) & 255) / 255,
        blue: (value & 255) / 255
    };
}

function appKitColor(rgb) {
    return $.NSColor.colorWithSRGBRedGreenBlueAlpha(
        rgb.red,
        rgb.green,
        rgb.blue,
        1
    );
}

function standardFolderImage() {
    var candidates = [
        "/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/GenericFolderIcon.icns",
        "/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/GenericFolderIcon.icon"
    ];
    var fileManager = $.NSFileManager.defaultManager;
    for (var index = 0; index < candidates.length; index += 1) {
        if (fileManager.fileExistsAtPath(candidates[index])) {
            var image = $.NSImage.alloc.initWithContentsOfFile(candidates[index]);
            if (!isNil(image)) {
                return image;
            }
        }
    }
    return $.NSWorkspace.sharedWorkspace.iconForFileType("public.folder");
}

function colorizedFolder(hex) {
    var base = standardFolderImage();
    if (isNil(base)) {
        fail("无法读取系统文件夹图标。");
    }

    var canvas = $.NSImage.alloc.initWithSize(CANVAS_SIZE);
    canvas.lockFocus;
    base.drawInRectFromRectOperationFraction(
        CANVAS_RECT,
        $.NSZeroRect,
        $.NSCompositingOperationSourceOver,
        1
    );
    if (hex !== null) {
        appKitColor(parseColor(hex)).set;
        $.NSRectFillUsingOperation(
            CANVAS_RECT,
            $.NSCompositingOperationSourceAtop
        );
        base.drawInRectFromRectOperationFraction(
            CANVAS_RECT,
            $.NSZeroRect,
            $.NSCompositingOperationLuminosity,
            1
        );
    }
    canvas.unlockFocus;
    return canvas;
}

function hasNativeFolderCustomization() {
    var version = $.NSProcessInfo.processInfo.operatingSystemVersion;
    return Number(version.majorVersion) >= NATIVE_FOLDER_CUSTOMIZATION_MAJOR;
}

function systemSymbolInk(hex) {
    if (!hasNativeFolderCustomization()) {
        return $.NSColor.blackColor.colorWithAlphaComponent(0.10);
    }
    if (hex === null) {
        return $.NSColor.whiteColor.colorWithAlphaComponent(0.94);
    }
    var rgb = parseColor(hex);
    var luminance = 0.2126 * rgb.red + 0.7152 * rgb.green + 0.0722 * rgb.blue;
    if (luminance > 0.72) {
        return $.NSColor.colorWithSRGBRedGreenBlueAlpha(0.12, 0.16, 0.20, 0.82);
    }
    return $.NSColor.whiteColor.colorWithAlphaComponent(0.94);
}

function fittedRect(size, box) {
    var width = Number(size.width);
    var height = Number(size.height);
    var scale = Math.min(Number(box.size.width) / width, Number(box.size.height) / height);
    var fittedWidth = width * scale;
    var fittedHeight = height * scale;
    return $.NSMakeRect(
        Number(box.origin.x) + (Number(box.size.width) - fittedWidth) / 2,
        Number(box.origin.y) + (Number(box.size.height) - fittedHeight) / 2,
        fittedWidth,
        fittedHeight
    );
}

function drawSystemSymbol(name, canvas, hex) {
    var raw = $.NSImage.imageWithSystemSymbolNameAccessibilityDescription(
        name,
        undefined
    );
    if (isNil(raw)) {
        fail("当前 macOS 不支持 SF Symbol：" + name);
    }
    var configuration = $.NSImageSymbolConfiguration.configurationWithPointSizeWeight(
        300,
        $.NSFontWeightSemibold
    );
    var symbol = raw.imageWithSymbolConfiguration(configuration);
    if (isNil(symbol)) {
        fail("无法配置 SF Symbol：" + name);
    }

    var symbolLayer = $.NSImage.alloc.initWithSize(CANVAS_SIZE);
    var box = $.NSMakeRect(315, 245, 394, 330);
    var destination = fittedRect(symbol.size, box);
    symbolLayer.lockFocus;
    symbol.drawInRectFromRectOperationFraction(
        destination,
        $.NSZeroRect,
        $.NSCompositingOperationSourceOver,
        1
    );
    systemSymbolInk(hex).set;
    $.NSRectFillUsingOperation(destination, $.NSCompositingOperationSourceIn);
    symbolLayer.unlockFocus;

    canvas.lockFocus;
    symbolLayer.drawInRectFromRectOperationFraction(
        CANVAS_RECT,
        $.NSZeroRect,
        $.NSCompositingOperationSourceOver,
        1
    );
    canvas.unlockFocus;
}

function drawEmoji(emoji, canvas) {
    var font = $.NSFont.fontWithNameSize("Apple Color Emoji", 285);
    if (isNil(font)) {
        font = $.NSFont.systemFontOfSize(285);
    }
    var attributes = $.NSDictionary.dictionaryWithObjectForKey(
        font,
        $.NSFontAttributeName
    );
    var text = $(emoji);
    var measured = text.sizeWithAttributes(attributes);
    var point = $.NSMakePoint(
        (CANVAS_PIXELS - Number(measured.width)) / 2,
        270
    );
    canvas.lockFocus;
    text.drawAtPointWithAttributes(point, attributes);
    canvas.unlockFocus;
}

function buildIcon(hex, symbolName, emoji) {
    var canvas = colorizedFolder(hex);
    if (symbolName !== null) {
        drawSystemSymbol(symbolName, canvas, hex);
    } else if (emoji !== null) {
        drawEmoji(emoji, canvas);
    }
    return canvas;
}

function writePNG(icon, path) {
    var representation = $.NSBitmapImageRep.imageRepWithData(
        icon.TIFFRepresentation
    );
    if (isNil(representation)) {
        fail("无法创建 PNG 位图。");
    }
    var data = representation.representationUsingTypeProperties(
        $.NSBitmapImageFileTypePNG,
        $.NSDictionary.dictionary
    );
    if (isNil(data) || !data.writeToFileAtomically(path, true)) {
        fail("无法写入 PNG：" + path);
    }
}

function setFolderIcon(path, hex, symbolName, emoji) {
    var icon = buildIcon(hex, symbolName, emoji);
    var result = $.NSWorkspace.sharedWorkspace.setIconForFileOptions(icon, path, 0);
    if (!result) {
        fail("Finder 拒绝设置文件夹图标：" + path);
    }
    $.NSWorkspace.sharedWorkspace.noteFileSystemChanged(path);
}

function resetFolderIcon(path) {
    var result = $.NSWorkspace.sharedWorkspace.setIconForFileOptions(
        undefined,
        path,
        0
    );
    if (!result) {
        fail("Finder 拒绝恢复默认图标：" + path);
    }
    $.NSWorkspace.sharedWorkspace.noteFileSystemChanged(path);
}

function checkSymbol(name) {
    var image = $.NSImage.imageWithSystemSymbolNameAccessibilityDescription(
        name,
        undefined
    );
    if (isNil(image)) {
        fail("当前 macOS 不支持 SF Symbol：" + name);
    }
}

function run(argv) {
    if (argv.length < 1) {
        fail("缺少操作。");
    }
    var command = argv[0];
    if (command === "check-symbol") {
        if (argv.length !== 2) {
            fail("check-symbol 需要一个 SF Symbol 名称。");
        }
        checkSymbol(argv[1]);
        return "ok";
    }
    if (command === "set") {
        if (argv.length !== 5) {
            fail("set 需要路径、颜色、系统符号和 emoji 参数。");
        }
        setFolderIcon(
            argv[1],
            optionalArgument(argv[2]),
            optionalArgument(argv[3]),
            optionalArgument(argv[4])
        );
        return "ok";
    }
    if (command === "reset") {
        if (argv.length !== 2) {
            fail("reset 需要一个文件夹路径。");
        }
        resetFolderIcon(argv[1]);
        return "ok";
    }
    if (command === "render") {
        if (argv.length !== 5) {
            fail("render 需要颜色、系统符号、emoji 和输出路径。");
        }
        writePNG(
            buildIcon(
                optionalArgument(argv[1]),
                optionalArgument(argv[2]),
                optionalArgument(argv[3])
            ),
            argv[4]
        );
        return "ok";
    }
    fail("不支持的操作：" + command);
}
