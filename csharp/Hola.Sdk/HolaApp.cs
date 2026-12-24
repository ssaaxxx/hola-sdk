namespace Hola.Sdk;

/// <summary>以业务对象操作一个站点和账号。所有操作与 Api 共享客户端和连接池。</summary>
public sealed class HolaApp : IDisposable
{
    /// <summary>底层资源接口。应用授权仍受所授权限限制。由 HolaApp 管理生命周期。</summary>
    public HolaClient Api { get; }
    /// <summary>打开与浏览会话。</summary>
    public ChatOperations Chats { get; }
    /// <summary>按账号查找联系人。</summary>
    public UserOperations Users { get; }
    /// <summary>查看余额和流水。</summary>
    public WalletOperations Wallet { get; }
    /// <summary>创建、核对和等待收款订单。</summary>
    public PaymentOperations Payments { get; }
    /// <summary>管理本人的农场。</summary>
    public FarmOperations Farm { get; }
    /// <summary>读取通知和设置免打扰。</summary>
    public NotificationOperations Notifications { get; }

    /// <summary>创建应用客户端。请求超时和 GET 重试次数同时适用于 Api。</summary>
    /// <param name="baseUrl">显式指定站点根地址，省略末尾的 /api。</param>
    /// <param name="token">个人 API 令牌原文，省略 Bearer 前缀。</param>
    /// <param name="timeout">单次请求超时，默认 100 秒。</param>
    /// <param name="maxReadRetries">读取的额外尝试次数，0～3，默认 0。写入和流式下载不会自动重试。</param>
    public HolaApp(string baseUrl, string token, TimeSpan? timeout = null, int maxReadRetries = 0)
        : this(new HolaClient(baseUrl, token, timeout, maxReadRetries)) { }

    internal HolaApp(HolaClient client)
    {
        Api = client;
        Chats = new(Api);
        Users = new(Api);
        Wallet = new(Api.Wallet);
        Payments = new(Api.Collections);
        Farm = new(Api.Farm);
        Notifications = new(Api.Notifications);
    }

    /// <summary>读取本次应用授权的用户标识和名称。仅适用于 HolaOAuth 登录的应用。</summary>
    public Task<HolaIdentity> MeAsync(CancellationToken cancellationToken = default) =>
        Api.MeAsync(cancellationToken);

    /// <summary>撤销本次应用授权。适用于用户主动断开应用，单纯退出程序只需 Dispose。</summary>
    public Task RevokeAsync(CancellationToken cancellationToken = default) =>
        Api.RevokeAsync(cancellationToken);

    /// <inheritdoc/>
    public void Dispose() => Api.Dispose();
}

/// <summary>核对高层接口提交的操作。只附加核对所需的编号，保留原异常类型及取消语义。</summary>
public static class WriteOperation
{
    private const string Key = "Hola.OperationId";
    private const string UploadKey = "Hola.UploadOperationId";
    private const string MediaKey = "Hola.MediaId";

    /// <summary>取得原操作编号。尚未分配编号或该接口不使用编号时返回 null。</summary>
    public static string? GetOperationId(this Exception exception) => exception.Data[Key] as string;

    /// <summary>聊天图片或文件发送失败时，取得其上传操作编号。</summary>
    public static string? GetUploadOperationId(this Exception exception) => exception.Data[UploadKey] as string;

    /// <summary>上传成功但后续发送失败时，取得已经确认的媒体编号。</summary>
    public static string? GetUploadedMediaId(this Exception exception) => exception.Data[MediaKey] as string;

    internal static void RecordUpload(Exception exception, string uploadId, string? mediaId)
    {
        if (exception.Data.IsReadOnly) return;
        exception.Data[UploadKey] = uploadId;
        if (mediaId is not null) exception.Data[MediaKey] = mediaId;
    }

    internal static async Task<T> RunAsync<T>(string? operationId, Func<string, Task<T>> submit)
    {
        var id = operationId ?? Guid.NewGuid().ToString("N");
        try
        {
            return await submit(id).ConfigureAwait(false);
        }
        catch (Exception exception)
        {
            if (!exception.Data.IsReadOnly && !exception.Data.Contains(Key)) exception.Data[Key] = id;
            throw;
        }
    }
}
