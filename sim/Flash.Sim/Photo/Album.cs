using Flash.Sim.Core;

namespace Flash.Sim.Photo;

/// <summary>A taken photo: its score plus an id the view uses to find the picture itself.</summary>
public sealed record PhotoEntry(int Id, PhotoScore Score, bool Sold = false);

/// <summary>The photos on the camera and at home.</summary>
public sealed class Album
{
    private readonly List<PhotoEntry> _photos = new();
    private int _nextId = 1;

    public IReadOnlyList<PhotoEntry> Photos => _photos;

    public PhotoEntry Add(PhotoScore score)
    {
        var entry = new PhotoEntry(_nextId++, score);
        _photos.Add(entry);
        return entry;
    }

    public void MarkSold(int id)
    {
        var i = _photos.FindIndex(p => p.Id == id);
        if (i >= 0) _photos[i] = _photos[i] with { Sold = true };
    }

    /// <summary>A loaded game's photos (new ones continue the numbering).</summary>
    public void Restore(IEnumerable<PhotoEntry> photos)
    {
        _photos.Clear();
        _photos.AddRange(photos);
        _nextId = _photos.Count == 0 ? 1 : _photos.Max(p => p.Id) + 1;
    }

    /// <summary>Confiscation: everything not yet sold is gone.</summary>
    public int Confiscate()
    {
        var n = _photos.RemoveAll(p => !p.Sold);
        return n;
    }
}
