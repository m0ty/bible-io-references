using System;
using System.IO;
using System.Text;
using BibleIO.References.Cli;

// Console output is UTF-8 with LF line endings on every platform, like the other packages.
var utf8 = new UTF8Encoding(false);
using var output = new StreamWriter(Console.OpenStandardOutput(), utf8) { NewLine = "\n", AutoFlush = true };
using var error = new StreamWriter(Console.OpenStandardError(), utf8) { NewLine = "\n", AutoFlush = true };

return CommandLine.Run(
    args,
    output,
    error,
    path =>
    {
        if (path is not null)
        {
            return File.ReadAllBytes(path);
        }

        using Stream input = Console.OpenStandardInput();
        using var buffer = new MemoryStream();
        input.CopyTo(buffer);
        return buffer.ToArray();
    });
