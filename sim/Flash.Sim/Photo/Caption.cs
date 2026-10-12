using Flash.Sim.Content;

namespace Flash.Sim.Photo;

public static class Caption
{
    public static string For(PhotoScore photo, ContentDb content, string locale = "en")
    {
        if (!photo.HasSubject) return locale == "nl" ? "Niemand te zien." : "Nobody in the frame.";
        var celeb = content.Celebs[photo.SubjectId!].Name.Get(locale);
        var moment = content.Moments[photo.MomentId!];
        var companion = photo.CompanionId is not null && content.Celebs.TryGetValue(photo.CompanionId, out var c)
            ? c.Name.Get(locale)
            : (locale == "nl" ? "een onbekende" : "a stranger");
        return moment.Caption.Get(locale).Replace("{celeb}", celeb).Replace("{companion}", companion);
    }
}
